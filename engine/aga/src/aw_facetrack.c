/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg facetrack (DBG-FACETRACK-73; the rules: aw_facetrack.h, aw_facetrack_rules.c; docs/CAMERA_MARKS.md "Face
 * tracking"). A camera with no other function than to show the front of a face, of a creature's head end or of a thing,
 * as the world runs on:
 *   dbg facetrack ID|NAME|ref N [N] [orbit] [dist N] [fov F]   track it (from anywhere: travelled to as dbg tp id goes)
 *   dbg facetrack                                              the find menu by type (people, creatures, items, objects)
 *   dbg facetrack orbit / front / status / off
 * WHAT IT REUSES, never copies: dbg tp id's world-wide id table and its travel (aw_tpplaces.c, aw_tp_id), dbg tp's
 * being lookup and teleport list names, dbg cam's reference lookup (AW_CamRefEdict) and orbit speed step
 * (AW_CamOrbitStep, AW_CAM_ORBIT_RATE), the NPC gallery's drawn-model measure (aw_gallery.c AW_GalleryDrawnPose, the
 * points of aw_gallery_view.c), the orbit's still camera (aw_view.c AW_ViewFixedStart: noclip, god, notarget, the
 * player's state kept and put back), dbg vanish (aw_vanish.c AW_VanishSet: no one sees, greets, chases, reports or
 * attacks the player), photo mode (aw_photo.c AW_PhotoModeSetCamera: its hide list, Ctrl+F and Ctrl+H), the debug
 * marks' place record and dbg recall's routes back (aw_dbgmark.c AW_DbgMarkPlace, aw_scene.c AW_SceneDebugRecall).
 * THE WORLD RUNS AS IT WOULD: nothing is paused, frozen, slowed or copied; no actor, script, schedule or timer is
 * touched. The player is the ghost of dbg vanish and stands at the camera (the camera's point is where the world is
 * loaded, sent and simulated, as for a player standing there), so the target is never left outside the loaded scene
 * as it walks; no actor sees, hears, greets, turns to, chases or reports a vanished player (aw_vanish.c and its readers).
 * THE WAY BACK: the place it was typed at (map, point, view, movement, god, notarget, vanish, photo mode) is kept at the
 * start; every end (off, Ctrl+X, Esc, the right button, the target gone, dead or unloaded, a map change it did not make,
 * its camera ended) puts the player back there: on the same map at once, exactly; elsewhere by dbg recall's routes,
 * then exactly on arrival. A load or New Game ends it without the way back (they place the player).
 * COST: off, one flag test a frame (screen.c) and one a key (keys.c): aw_facetrack_on; nothing allocated. On: the
 * target's drawn head posed once a frame (its head points only; a creature without a head bone its whole model twice),
 * one trace, and the bones block (AW_SKEL_MAX_BONES matrices) held while it runs; the menu holds the id list (40 bytes an
 * id, read page by page when it does not fit) and one byte an id while it is open.
 */
#include <stdarg.h>
#include "quakedef.h"
#include "aw_skel.h"
#include "aw_rigidhead.h"
#include "aw_gallery_view.h"
#include "aw_facetrack.h"
#include "aw_view.h"
#include "aw_cam.h"
#include "aw_vanish.h"
#include "aw_listbox.h"
#include "aw_world.h"
#include "aw_dbgmark.h"
#include "aw_aimat.h"
#include "aw_reset.h"
#include "aw_tryalloc.h"
#include "aw_format.h"
#include "aw_debuguse.h"

int AW_SceneStarting(void);                         /* aw_scene.c: a load is pending */
extern int con_notify_quiet;                        /* console.c */
extern void (*aw_save_load_started)(void);          /* aw_save.c */
extern float verticalFieldOfView;                   /* r_main.c */

#define FT_BEING_WAIT	8.0		/* seconds after the arrival a being of its scene is looked for (dbg tp waits 3) */
#define FT_TRAVEL_WAIT	40.0	/* seconds a travel or the way back may take before it is given up */
#define FT_UNDRAWN_WAIT	2.0		/* seconds the target may go undrawn before the camera ends */
#define FT_SETTLE		0.5		/* seconds after a load before the arrival is looked at (dbg tp id's arrival runs first) */
#define FT_BOX_HALF		16.0f	/* an object with no box (its placed point only): framed as a box this big each way */
#define USAGE "Usage: dbg facetrack ID [orbit] [dist N]\n" \
	"  ID is a record id, a shown name or ref N; ID N for copy N; fov F for the view's width; while it runs: orbit,\n" \
	"  front, status, off. Alone it opens the find menu. orbit circles the head; dist N puts the camera N units from\n" \
	"  the head's middle (else where the whole head fits);\n" \
	"  Ctrl+X, Esc, the right button or dbg facetrack off: back to where you typed it.\n"

enum {FT_IDLE,FT_TRAVEL,FT_TRACK,FT_RETURN};
enum {FT_KIND_BEING,FT_KIND_EDICT,FT_KIND_OBJECT};
static const char *const part_words[]={"the head (the points on its head bone, as drawn this frame)",
	"the front of its head end (no head bone: the front share of the model along its facing)",
	"the whole model (no head bone and too few points in front)","its box"};

int aw_facetrack_on;
static cvar_t hint_cvar={"aw_facetrack_hint","1"};
static int menu_orbit,menu_distance;                /* the menu's bottom row: kept for the game session, not saved */
static float (*bones)[3][4];                        /* the drawn pose, held while it tracks */
static struct {
	int stage,kind,part,orbit,orbit_pending,camera,place_said,blocked,hint_hidden,head,fov_set;
	float distance,fov_back,rate,orbit_yaw,orbit_pitch;
	/* the target: a being or an edict by its number, or a placement (dbg tp id's row) */
	char id[AW_TP_ID+32],map[AW_TP_MAP];long copy,copies;unsigned long reference;int placed_kind;float point[3];
	int edict;
	float centre[3],half_width,half_height,facing[3];int measured;
	/* the head's turn: its bone's rotation in the table's idle pose (the head looks ahead there) */
	const void *ref_table;int ref_head;float ref[3][3];
	/* the place it was typed at */
	struct {int set,vanish,photo;float origin[3],view[3],angles[3],movetype,flags;qboolean anglehack;char map[64];
	        model_t *world;double time;aw_dbgmark_t mark;} start;
	/* the run */
	char scene[64];model_t *world;double since,settled,last,undrawn_since;
	aw_ft_ease_t ease;aw_ft_camera_t cam;
} ft;
/* the animation table store's slot T about to hold another table (aw_skel_release.c AW_SkelRebound, v0.0.76; NULL every
 * slot): the head's reference turn read on it is not the new table's */
void AW_FaceTrackTableForget(const void *t);
void AW_FaceTrackTableForget(const void *t){
	if(!t || ft.ref_table==t)ft.ref_table=NULL;
}

static void say(const char *fmt,...) __attribute__((format(printf,1,2)));
static void say(const char *fmt,...){
	va_list ap;char line[640];
	va_start(ap,fmt);Q_vsnprintf(line,sizeof(line),fmt,ap);va_end(ap);
	con_notify_quiet=1;Con_Printf("%s",line);con_notify_quiet=0;   /* the console only, never over the picture */
}
static edict_t *player(void){
	if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict || cls.state!=ca_connected)return NULL;
	return svs.clients[0].edict;
}
static const char *edict_id(edict_t *e){
	eval_t *v=GetEdictFieldValue(e,"aw_source_id");
	return v && v->string?pr_strings+v->string:"";
}
static unsigned long edict_ref(edict_t *e){
	eval_t *v=GetEdictFieldValue(e,"aw_ref");
	return v && v->_float>0?(unsigned long)v->_float:0;
}
static const char *kind_word(void){
	edict_t *e;
	if(ft.kind==FT_KIND_OBJECT)return ft.placed_kind==AW_TPI_ITEM?"item":"object";
	if(ft.edict<=0 || ft.edict>=sv.num_edicts)return "target";
	e=EDICT_NUM(ft.edict);
	if(ft.kind==FT_KIND_EDICT)return "entity";
	return e->v.classname && !strcmp(pr_strings+e->v.classname,"aw_creature")?"creature":"person";
}

/* ---- the place it was typed at, and the way back ---- */
static void record_start(edict_t *p){
	memset(&ft.start,0,sizeof(ft.start));
	VectorCopy(p->v.origin,ft.start.origin);VectorCopy(cl.viewangles,ft.start.view);VectorCopy(p->v.angles,ft.start.angles);
	ft.start.movetype=p->v.movetype;ft.start.flags=p->v.flags;ft.start.anglehack=noclip_anglehack;
	ft.start.vanish=AW_VanishOn();ft.start.photo=AW_PhotoModeActive();
	Q_snprintf(ft.start.map,sizeof(ft.start.map),"%s",sv.name);ft.start.world=sv.worldmodel;ft.start.time=sv.time;
	if(!AW_DbgMarkPlace(p,&ft.start.mark))ft.start.mark.map[0]=0;
	ft.start.set=1;
}
/* movement, god, notarget and vanish as they were at the start */
static void restore_switches(edict_t *p){
	if(p){
		VectorCopy(vec3_origin,p->v.velocity);
		p->v.movetype=ft.start.movetype;p->v.flags=ft.start.flags;noclip_anglehack=ft.start.anglehack;
		SV_LinkEdict(p,false);
	}
	AW_VanishSet(ft.start.vanish);
}
static void put_back(edict_t *p){
	VectorCopy(ft.start.origin,p->v.origin);
	V_StopPitchDrift();VectorCopy(ft.start.view,cl.viewangles);VectorCopy(ft.start.angles,p->v.angles);p->v.fixangle=1;
	restore_switches(p);
}
static void say_back(void){
	say("Face tracking: back at map %s (%s), %ld %ld %ld, facing %.0f, tilt %.0f (down positive); movement, god, "
	    "notarget, vanish and photo mode as they were.\n",ft.start.map,ft.start.mark.place[0]?ft.start.mark.place:"-",
	    (long)ft.start.origin[0],(long)ft.start.origin[1],(long)ft.start.origin[2],ft.start.view[YAW],ft.start.view[PITCH]);
}
static void idle(void){
	if(bones){free(bones);bones=NULL;}
	memset(&ft,0,sizeof(ft));aw_facetrack_on=0;
}
/* The camera, the view's fov and photo mode given back; the player put back where it was typed (BACK), WHY said. */
static void end_track(const char *why,int back){
	edict_t *p=player();
	if(!ft.stage)return;
	if(ft.camera && AW_ViewCameraMove()==AW_VIEW_CAM_FIXED)AW_ViewOrbitEnd(0);   /* the still camera ours: the player as it found him */
	ft.camera=0;
	if(bones){free(bones);bones=NULL;}
	if(ft.fov_set){Cvar_SetValue("fov",ft.fov_back);ft.fov_set=0;}
	if(!ft.start.photo)AW_PhotoModeSetCamera(0);
	if(why)say("Face tracking ended: %s.\n",why);
	if(!back || !p || !ft.start.set){restore_switches(p);idle();return;}
	if(!strcmp(sv.name,ft.start.map) && sv.worldmodel==ft.start.world && sv.time>=ft.start.time){
		put_back(p);say_back();idle();return;
	}
	if(ft.start.mark.map[0] && AW_SceneDebugRecall(ft.start.mark.global?ft.start.mark.ground:NULL,ft.start.mark.map,
	                                               ft.start.mark.point,ft.start.mark.yaw,ft.start.mark.pitch,
	                                               "dbg facetrack back")){
		ft.stage=FT_RETURN;ft.since=realtime;ft.settled=0;
		say("Face tracking: on the way back to map %s (%s).\n",ft.start.map,ft.start.mark.place[0]?ft.start.mark.place:"-");
		return;
	}
	say("Face tracking: the way back to map %s is not possible now (a load runs, the story holds the player, or the map "
	    "is not on this disk); you stay here, movement and switches as they were.\n",ft.start.map);
	restore_switches(p);idle();
}
static void return_frame(void){
	edict_t *p;
	if(AW_SceneStarting() || cls.signon!=SIGNONS){
		ft.settled=0;
		if(realtime-ft.since>FT_TRAVEL_WAIT){say("Face tracking: the way back did not arrive; movement and switches as they were.\n");restore_switches(player());idle();}
		return;
	}
	if(!ft.settled){ft.settled=realtime;return;}
	if(realtime-ft.settled<FT_SETTLE)return;
	if(!(p=player())){idle();return;}
	if(!strcmp(sv.name,ft.start.map)){put_back(p);say_back();}
	else {restore_switches(p);say("Face tracking: back by the debug teleport's route to map %s (%s); movement and switches as they were.\n",sv.name,ft.start.mark.place);}
	idle();
}

/* ---- the place line ---- */
static void place_line(const char *head){
	long cx=0,cy=0;char cell[64];const char *region=NULL;int where;vec3_t at,g;unsigned long ref=ft.reference;
	edict_t *e=NULL;
	if(ft.kind!=FT_KIND_OBJECT && ft.edict>0 && ft.edict<sv.num_edicts){
		e=EDICT_NUM(ft.edict);VectorCopy(e->v.origin,at);ref=edict_ref(e);
	}else VectorCopy(ft.centre,at);
	where=AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region);
	if(where==1 && AW_WorldToSource(sv.name,at,g))
		say("Face tracking %s: map %s, Exterior, cell %ld,%ld (%s); %s %s, reference %lu, local %ld %ld %ld, global %ld %ld "
		    "%ld; ",head,sv.name,cx,cy,region?region:"region unknown",kind_word(),ft.id,ref,(long)at[0],(long)at[1],
		    (long)at[2],(long)g[0],(long)g[1],(long)g[2]);
	else
		say("Face tracking %s: map %s, Interior, cell \"%s\"; %s %s, reference %lu, local %ld %ld %ld; ",head,sv.name,
		    where==2?cell:"unknown",kind_word(),ft.id,ref,(long)at[0],(long)at[1],(long)at[2]);
	say("camera %ld %ld %ld, facing %.0f, tilt %.0f (down positive); %s at %.0f units (the whole head fits at %.0f); "
	    "framed: %s\n",(long)ft.cam.origin[0],(long)ft.cam.origin[1],(long)ft.cam.origin[2],ft.cam.angles[YAW],
	    ft.cam.angles[PITCH],ft.orbit?"orbit":"front",ft.cam.distance,ft.cam.fit,part_words[ft.part]);
}

/* ---- the measure of the drawn target (aw_facetrack_rules.c AW_FaceTrackMeasure: the head's facing and points) ---- */
/* The drawn model's head (its bone's own points) and facing, this frame; the head bone's idle rotation computed once a
 * table (the bones block posed for it, then the drawn pose again). 0 when it is not drawn as a model. */
static int measure_being(entity_t *ce,aw_ft_frame_t *fr){
	aw_gview_own_t own;aw_gview_actor_t a;aw_skel_block_t block;aw_ft_measure_t m;const unsigned char *frame=NULL;
	int numverts=0,head=-1,skel,part;const aw_skel_table_t *t;
	AW_GalleryDrawnBegin(ce,&own);
	if(!ce->model || ce->model->type!=mod_alias){AW_GalleryDrawnEnd(ce,&own);return 0;}
	t=(const aw_skel_table_t *)((aliashdr_t *)Mod_Extradata(ce->model))->aw_skel_table;
	skel=AW_GalleryDrawnPose(ce,&a,bones,&block,&head,&frame,&numverts);
	memset(&m,0,sizeof(m));m.a=&a;m.head=-1;
	m.orbit=ft.orbit;m.orbit_yaw=ft.orbit_yaw;m.orbit_pitch=ft.orbit_pitch;
	m.tan_x=r_refdef.horizontalFieldOfView*.5f;m.tan_y=verticalFieldOfView*.5f;m.fill=AW_FT_FILL;   /* this frame's view */
	if(skel){
		m.verts=block.data;m.numverts=numverts;m.rest_scale=block.rest_scale;m.pose_origin=block.pose_origin;
		m.pose_step=block.pose_step;m.head=head;
		if(head>=0 && t){
			if(ft.ref_table!=(const void *)t || ft.ref_head!=head){
				ft.ref_table=t;ft.ref_head=head;
				if(!AW_FaceTrackHeadRef(t,head,bones,ft.ref) || !R_AliasEntityBones(ce,bones)){   /* the drawn pose again */
					ft.ref_table=NULL;AW_GalleryDrawnEnd(ce,&own);return 0;
				}
			}
			m.ref=(const float (*)[3])ft.ref;
		}
		m.bones=(const float (*)[3][4])bones;
	}else if(frame){m.verts=frame;m.numverts=numverts;}
	else{AW_GalleryDrawnEnd(ce,&own);return 0;}
	part=AW_FaceTrackMeasure(&m,fr,ft.facing);
	AW_GalleryDrawnEnd(ce,&own);
	if(part<0)return 0;
	ft.part=part;
	return 1;
}

/* ---- the run ---- */
static void begin_tracking(edict_t *e){
	ft.stage=FT_TRACK;ft.edict=e?NUM_FOR_EDICT(e):0;
	Q_snprintf(ft.scene,sizeof(ft.scene),"%s",sv.name);ft.world=sv.worldmodel;
	ft.last=realtime;ft.place_said=0;ft.blocked=0;ft.undrawn_since=0;memset(&ft.ease,0,sizeof(ft.ease));
	memset(&ft.cam,0,sizeof(ft.cam));
	if(e && !ft.id[0])Q_snprintf(ft.id,sizeof(ft.id),"%s",edict_id(e));
	Con_ClearNotify();   /* the travel's lines off the picture */
}
/* an object at its placement, once dbg tp id has put the player in reach of it facing it: its box as dbg tp id measures
 * it (INTERACT-AIMS-UNMEASURED-PLACED-POINT-74: outdoors too, the use key's own box, a room placement or a drawn model),
 * else its placed point; the camera looks the way the arrival looks */
static void object_begin(void){
	vec3_t at;
	ft.measured=0;
	if(ft.map[0]){
		if(strcmp(ft.map,sv.name)){end_track("the travel did not reach its room",1);return;}
		VectorCopy(ft.point,at);
	}else if(!AW_SourceToWorld(sv.name,ft.point,at)){end_track("the travel did not reach its land",1);return;}
	ft.measured=AW_TpIdMeasure(ft.map,ft.reference,at,ft.centre,&ft.half_width,&ft.half_height);
	if(!ft.measured){VectorCopy(at,ft.centre);ft.half_width=ft.half_height=FT_BOX_HALF;}
	AW_FaceTrackFacing(cl.viewangles[YAW],cl.viewangles[PITCH],ft.facing);
	ft.part=AW_FT_PART_BOX;
	begin_tracking(NULL);
	if(!ft.measured)say("Face tracking: %s's height and size are not measured (no box of it in this scene): framed as a "
	                    "box of %.0f units round its placed point.\n",ft.id,FT_BOX_HALF*2);
	if(!ft.measured)return;
	say("Face tracking: %s has no facing in the id table: framed from the side dbg tp id's arrival faces it from.\n",ft.id);
}
static void travel_frame(void){
	edict_t *p=player(),*e;
	if(!p){end_track("the game ended",0);return;}
	if(realtime-ft.since>FT_TRAVEL_WAIT){end_track("the travel did not arrive in time",1);return;}
	if(AW_SceneStarting() || cls.signon!=SIGNONS){ft.settled=0;return;}
	if(!ft.settled){ft.settled=realtime;return;}
	if(realtime-ft.settled<FT_SETTLE)return;
	if(ft.kind==FT_KIND_OBJECT){object_begin();return;}
	if((e=AW_TpLiveBeing(ft.id,p->v.origin))){begin_tracking(e);return;}
	if(realtime-ft.settled>FT_BEING_WAIT){
		char why[160];
		Q_snprintf(why,sizeof(why),"%s is not in its scene now (map %s): its schedule or a script may have taken it "
		           "elsewhere",ft.id,sv.name);
		end_track(why,1);
	}
}
static void track_frame(void){
	edict_t *p=player(),*e=NULL;entity_t *ce;aw_ft_frame_t fr;aw_ft_camera_t cam;float dt;trace_t tr;
	if(!p){end_track("the game ended",0);return;}
	if(strcmp(sv.name,ft.scene) || sv.worldmodel!=ft.world){end_track("the map changed under it",1);return;}
	if(ft.camera && AW_ViewCameraMove()!=AW_VIEW_CAM_FIXED){end_track("its camera was ended by another camera command",1);return;}
	dt=(float)(realtime-ft.last);ft.last=realtime;
	if(ft.orbit_pending){ft.orbit=0;}   /* orbit asked before the first frame: it starts from the front's own angles */
	if(ft.orbit && !cl.paused && dt>0 && dt<1){   /* no floor (FINTRZ: the 68040 traps it) */
		ft.orbit_yaw+=ft.rate*dt;
		while(ft.orbit_yaw>=360)ft.orbit_yaw-=360;
		while(ft.orbit_yaw<0)ft.orbit_yaw+=360;
	}
	if(ft.kind!=FT_KIND_OBJECT){
		const char *id;
		if(ft.edict<=0 || ft.edict>=sv.num_edicts || (e=EDICT_NUM(ft.edict))->free ||
		   (ft.kind==FT_KIND_BEING && (id=edict_id(e))[0] && Q_strcasecmp((char *)id,ft.id))){
			end_track("the target is gone (unloaded)",1);return;
		}
		if(ft.kind==FT_KIND_BEING && !AW_TpLiveActor(e)){end_track("the target died",1);return;}
	}
	ce=ft.kind!=FT_KIND_OBJECT && ft.edict<cl.num_entities?&cl_entities[ft.edict]:NULL;
	if(ce && ce->model && ce->model->type==mod_alias && measure_being(ce,&fr))ft.undrawn_since=0;   /* its drawn head */
	else if(ft.kind==FT_KIND_BEING){
		if(!ft.undrawn_since)ft.undrawn_since=realtime;
		else if(realtime-ft.undrawn_since>FT_UNDRAWN_WAIT)end_track("the target is not drawn (outside the scene's view)",1);
		return;
	}else{
		/* a thing: its box (an entity's own, a placement's measured or round its point), from the side chosen at the start */
		float facing[3],centre[3],hw=ft.half_width,hh=ft.half_height;
		if(ft.kind==FT_KIND_EDICT){
			VectorAdd(e->v.absmin,e->v.absmax,centre);VectorScale(centre,.5f,centre);
			hw=(e->v.absmax[0]-e->v.absmin[0]>e->v.absmax[1]-e->v.absmin[1]?e->v.absmax[0]-e->v.absmin[0]:
			    e->v.absmax[1]-e->v.absmin[1])*.5f;
			hh=(e->v.absmax[2]-e->v.absmin[2])*.5f;
			if(hw<FT_BOX_HALF*.5f)hw=FT_BOX_HALF*.5f;   /* a point entity: a small box round its point */
			if(hh<FT_BOX_HALF*.5f)hh=FT_BOX_HALF*.5f;
			VectorCopy(centre,ft.centre);
		}else VectorCopy(ft.centre,centre);
		if(ft.orbit)AW_FaceTrackFacing(ft.orbit_yaw,ft.orbit_pitch,facing);
		else VectorCopy(ft.facing,facing);
		AW_FaceTrackBegin(&fr,facing);
		AW_FaceTrackLens(&fr,r_refdef.horizontalFieldOfView*.5f,verticalFieldOfView*.5f,AW_FT_FILL);
		AW_FaceTrackBox(&fr,centre,hw,hh);
		ft.part=AW_FT_PART_BOX;
	}
	if(!AW_FaceTrackCamera(&fr,AW_FT_NEAR,ft.distance,&cam))return;
	if(ft.orbit_pending){ft.orbit_pending=0;ft.orbit=1;ft.orbit_yaw=cam.angles[YAW];ft.orbit_pitch=cam.angles[PITCH];}
	AW_FaceTrackEase(&ft.ease,&cam,ft.ease.ready?dt:-1.0f,AW_FT_EASE_RATE,&ft.cam);
	/* a wall between the face and the camera: the camera stays in front of the face (no pull-in), said once */
	tr=SV_Move(ft.cam.aim,vec3_origin,vec3_origin,ft.cam.origin,MOVE_NOMONSTERS,p);
	if(tr.fraction<1 && !ft.blocked){
		ft.blocked=1;
		say("Face tracking: no clear spot in front of the face (a wall %.0f units from it): the camera stays in front, "
		    "seen through the wall.\n",tr.fraction*ft.cam.distance);
	}else if(tr.fraction>=1)ft.blocked=0;
	if(!AW_ViewFixedStart(ft.cam.origin,ft.cam.angles,1)){end_track("no live player to hold the camera",1);return;}
	ft.camera=1;
	/* the ghost stands at the camera: the world is loaded, sent and run there, as for a player standing there */
	VectorSubtract(ft.cam.origin,p->v.view_ofs,p->v.origin);VectorCopy(vec3_origin,p->v.velocity);SV_LinkEdict(p,false);
	if(!ft.place_said){ft.place_said=1;place_line("on");}
}
static void hint_draw(void){
	static const char text[]="Ctrl+X: leave face tracking";
	int w,y;
	if(!hint_cvar.value || ft.hint_hidden || ft.stage!=FT_TRACK)return;
	w=AW_UIWidth(text);y=r_refdef.vrect.y+r_refdef.vrect.height-4-(AW_UIFontSize()?AW_UIFontSize():8);
	AW_UIText(r_refdef.vrect.x+(r_refdef.vrect.width-w)/2,y,text,-1);
}
void AW_FaceTrackFrame(void){
	if(ft.stage==FT_TRAVEL)travel_frame();
	else if(ft.stage==FT_TRACK)track_frame();
	else if(ft.stage==FT_RETURN)return_frame();
	if(ft.stage==FT_TRACK)hint_draw();
}
int AW_FaceTrackKey(int key,int control){
	if(ft.stage!=FT_TRAVEL && ft.stage!=FT_TRACK)return 0;
	if(control && (key=='x' || key=='X')){end_track("Ctrl+X",1);return 1;}
	if(control && (key=='h' || key=='H')){ft.hint_hidden=!ft.hint_hidden;return 0;}   /* photo mode's Ctrl+H follows */
	if(key==K_ESCAPE){end_track("Esc",1);return 1;}
	if(key==K_MOUSE2){end_track("the right button",1);return 1;}
	/* on the way there the keys stay the game's (the console among them); the still camera takes every game key after */
	if(ft.stage==FT_TRACK && ft.orbit){   /* the orbit's speed keys, dbg cam orbit's step */
		if(key=='+' || key=='=')ft.rate=AW_CamOrbitStep(ft.rate,1);
		else if(key=='-')ft.rate=AW_CamOrbitStep(ft.rate,0);
		else if(key=='0')ft.rate=0;
		else return 0;
		say("Face tracking: orbit %.0f degrees a second.\n",ft.rate);
		return 1;
	}
	return 0;
}

/* ---- the command ---- */
static void set_orbit(int on){
	ft.orbit=on;ft.orbit_pending=0;
	if(on){
		/* from where the camera is; before its first frame, from the front's own angles (track_frame) */
		if(ft.stage==FT_TRACK && ft.cam.distance>0){ft.orbit_yaw=ft.cam.angles[YAW];ft.orbit_pitch=ft.cam.angles[PITCH];}
		else{ft.orbit=0;ft.orbit_pending=1;}
		if(!ft.rate)ft.rate=AW_CAM_ORBIT_RATE;
		say("Face tracking: orbit round the head, %.0f degrees a second (+ and - change it, 0 holds); dbg facetrack "
		    "front faces it again.\n",ft.rate);
	}else say("Face tracking: the front of the face.\n");
}
/* a live being of this scene by its record id or its shown name, the nearest */
static edict_t *live_here(const char *text,const float *near){
	edict_t *e,*best;int i;float d,bd=0;vec3_t delta;
	if((best=AW_TpLiveBeing(text,near)))return best;
	for(i=1;i<sv.num_edicts;i++){
		e=EDICT_NUM(i);
		if(!AW_TpLiveActor(e) || !e->v.netname || !AW_AimAtSameName(pr_strings+e->v.netname,text))continue;
		VectorSubtract(e->v.origin,near,delta);d=DotProduct(delta,delta);
		if(!best || d<bd){best=e;bd=d;}
	}
	return best;
}
static void start(const aw_ft_args_t *a){
	edict_t *p=player(),*e=NULL;FILE *f=NULL;long size,base,first=-1,count=0;char named[AW_TP_ID];aw_tp_place_t row;
	int n,k;
	if(!p || p->v.health<=0){say("dbg facetrack: start a game first (a live player).\n");return;}
	if(ft.stage==FT_RETURN){say("dbg facetrack: on the way back; type it again once arrived.\n");return;}
	memset(&row,0,sizeof(row));named[0]=0;
	if(a->ref){
		if(!(n=AW_CamRefEdict(a->ref))){say("dbg facetrack: no entity with reference %ld on this map; nothing changed.\n",a->ref);return;}
		e=EDICT_NUM(n);
	}else if(!a->copy)e=live_here(a->id,p->v.origin);
	if(!e){
		size=COM_FOpenFile((char *)"tp-ids.lut",&f);
		if(size<AW_TPI_HEADER || !f){
			if(f)fclose(f);
			say("dbg facetrack: %s is not in this scene and this disk has no id table (tp-ids.lut); nothing changed.\n",a->id);
			return;
		}
		base=ftell(f);
		first=AW_TpIdsFind(f,base,size,a->id,&count,named);
		if(first<0){   /* a shown name of the teleport list's people and creatures */
			char from_name[AW_TP_ID+8];int r=AW_TpNameToId(a->id,from_name,sizeof(from_name));
			if(r==-2){fclose(f);say("dbg facetrack: several names hold \"%s\": type more of it, or its record id; nothing changed.\n",a->id);return;}
			if(r==1)first=AW_TpIdsFind(f,base,size,from_name,&count,named);
		}
		if(first<0){fclose(f);say("dbg facetrack: %s is not placed anywhere (not in this scene, not in the id table); nothing changed.\n",a->id);return;}
		if(count>1 && !a->copy){
			fclose(f);
			say("dbg facetrack: %s is placed %ld times; dbg facetrack %s N tracks copy N (the list follows); nothing changed.\n",named,count,named);
			Cbuf_AddText(va("aw_tp_id \"%s\"\n",named));
			return;
		}
		if(a->copy>count){fclose(f);say("dbg facetrack: %s has %ld placements, not %ld; nothing changed.\n",named,count,a->copy);return;}
		k=AW_TpIdsPlace(f,base,size,first+(a->copy?a->copy-1:0),named,&row);
		fclose(f);
		if(!k){say("dbg facetrack: tp-ids.lut is unreadable; nothing changed.\n");return;}
		/* the being may be in this scene after all (the copy asked for): then no travel */
		if((row.flags&AW_TP_BEING) && ((row.map[0] && !strcmp(row.map,sv.name)) || !row.map[0]))e=AW_TpLiveBeing(row.id,p->v.origin);
	}
	if(!(bones=bones?bones:(float (*)[3][4])AW_TryMalloc(sizeof(float)*12*AW_SKEL_MAX_BONES))){say("dbg facetrack: not enough memory for the bones; nothing changed.\n");return;}
	if(!ft.stage){
		if(AW_ViewCameraMove()!=AW_VIEW_CAM_NONE)AW_ViewOrbitEnd(1);   /* another camera move: the player put back first */
		record_start(p);
	}else if(ft.camera && AW_ViewCameraMove()==AW_VIEW_CAM_FIXED){AW_ViewOrbitEnd(0);ft.camera=0;}
	/* the ghost and the clean view (dbg vanish, photo mode) */
	AW_VanishSet(1);
	if(!AW_PhotoModeActive())AW_PhotoModeSetCamera(1);
	if(a->fov>0){if(!ft.fov_set){ft.fov_back=Cvar_VariableValue("fov");ft.fov_set=1;}Cvar_SetValue("fov",a->fov);}
	aw_facetrack_on=1;
	ft.orbit=ft.orbit_pending=0;ft.distance=a->distance;ft.rate=AW_CAM_ORBIT_RATE;ft.reference=0;ft.map[0]=0;ft.edict=0;
	ft.ref_table=NULL;ft.copy=a->copy;ft.copies=count;
	/* a thing drawn without a model's front (a door, a box): seen from the side the view looks at it from now */
	AW_FaceTrackFacing(cl.viewangles[YAW],cl.viewangles[PITCH],ft.facing);
	if(e){
		ft.kind=AW_TpLiveActor(e)?FT_KIND_BEING:FT_KIND_EDICT;
		Q_snprintf(ft.id,sizeof(ft.id),"%s",edict_id(e)[0]?edict_id(e):a->id);
		begin_tracking(e);
	}else{
		ft.kind=(row.flags&AW_TP_BEING)?FT_KIND_BEING:FT_KIND_OBJECT;ft.placed_kind=row.kind;
		Q_snprintf(ft.id,sizeof(ft.id),"%s",row.id);Q_snprintf(ft.map,sizeof(ft.map),"%s",row.map);
		ft.reference=row.reference;ft.point[0]=(float)row.x;ft.point[1]=(float)row.y;ft.point[2]=(float)row.z;
		ft.stage=FT_TRAVEL;ft.since=realtime;ft.settled=0;
		say("Face tracking: travelling to %s%s (map %s), as dbg tp id goes.\n",ft.id,count>1?" (the copy asked for)":"",
		    row.map[0]?row.map:"outdoors");
		Cbuf_AddText(count>1?va("aw_tp_id \"%s\" %ld\n",row.id,a->copy):va("aw_tp_id \"%s\"\n",row.id));
	}
	if(a->orbit)set_orbit(1);
}
static void status(void){
	if(!ft.stage){say("Face tracking is off. "USAGE);return;}
	if(ft.stage==FT_TRAVEL){say("Face tracking: travelling to %s.\n",ft.id);return;}
	if(ft.stage==FT_RETURN){say("Face tracking: on the way back to map %s.\n",ft.start.map);return;}
	place_line("status");
}

/* ---- the menu: dbg tp id's table by type, a row for each id ---- */
static const char *const menu_names[]={"All","People","Creatures","Items","Objects"};
static struct {
	unsigned char *ids,*kinds,page[AW_TPI_ID_ROW*64];FILE *f;long base,count,page_first,page_rows;
	char label[AW_TPI_ID_ROW+24],setting[48];
} menu;
static unsigned long be32(const unsigned char *b){return (unsigned long)b[0]<<24|(unsigned long)b[1]<<16|(unsigned long)b[2]<<8|b[3];}
static const unsigned char *menu_row(long i){
	long rows;
	if(i<0 || i>=menu.count)return NULL;
	if(menu.ids)return menu.ids+i*AW_TPI_ID_ROW;
	if(i<menu.page_first || i>=menu.page_first+menu.page_rows){   /* paged: 64 id rows a read */
		rows=(long)(sizeof(menu.page)/AW_TPI_ID_ROW);
		if(i+rows>menu.count)rows=menu.count-i;
		menu.page_rows=0;
		if(fseek(menu.f,menu.base+AW_TPI_HEADER+i*AW_TPI_ID_ROW,SEEK_SET) ||
		   fread(menu.page,AW_TPI_ID_ROW,(size_t)rows,menu.f)!=(size_t)rows)return NULL;
		menu.page_first=i;menu.page_rows=rows;
	}
	return menu.page+(i-menu.page_first)*AW_TPI_ID_ROW;
}
static int menu_category_of(int kind){
	return kind==AW_TPI_PERSON?1:kind==AW_TPI_CREATURE || kind==AW_TPI_LEVELLED?2:kind==AW_TPI_ITEM?3:4;
}
static const char *const kind_words[AW_TPI_KINDS]={"?","person","creature","container","door","activator","light",
	"item","levelled"};
static const char *menu_label(void *ctx,int row){
	const unsigned char *r=menu_row(row);int kind=menu.kinds[row];char id[AW_TP_ID+1];(void)ctx;
	if(!r)return "";
	memcpy(id,r,AW_TP_ID);id[AW_TP_ID]=0;
	Q_snprintf(menu.label,sizeof(menu.label),"%s\t%s",id,kind<AW_TPI_KINDS?kind_words[kind]:"?");
	return menu.label;
}
static int menu_category(void *ctx,int row){(void)ctx;return menu_category_of(menu.kinds[row]);}
static const char *menu_setting(void *ctx){
	(void)ctx;Q_snprintf(menu.setting,sizeof(menu.setting),"Distance: < %s >",AW_FaceTrackDistanceName(menu_distance));
	return menu.setting;
}
static void menu_step(void *ctx,int delta){(void)ctx;menu_distance=AW_FaceTrackDistanceStep(menu_distance,delta);}
static void menu_chosen(void *ctx,int row){
	const unsigned char *r=menu_row(row);char id[AW_TP_ID+1],command[160];long copies;
	(void)ctx;
	if(!r)return;
	memcpy(id,r,AW_TP_ID);id[AW_TP_ID]=0;copies=(long)be32(r+AW_TP_ID+4);
	if(AW_FaceTrackMenuLine(id,copies,menu_orbit,menu_distance,command,sizeof(command))<0){
		say("dbg facetrack: %s cannot be typed as a command; nothing changed.\n",id);return;
	}
	if(copies>1)say("Face tracking: %s is placed %ld times: copy 1 (dbg facetrack %s N for another).\n",id,copies,id);
	Cbuf_AddText(command);
}
static void menu_closed(void *ctx){
	(void)ctx;
	if(menu.ids)free(menu.ids);
	if(menu.kinds)free(menu.kinds);
	if(menu.f)fclose(menu.f);
	memset(&menu,0,sizeof(menu));
}
static int menu_open(void){
	FILE *f=NULL;long size,base,ids,places,maps,i,window=-1,have=0,at;aw_listbox_spec_t s;unsigned char *buf;
	const unsigned char *r;
	if(AW_ListBoxActive())return 1;
	size=COM_FOpenFile((char *)"tp-ids.lut",&f);
	if(size<AW_TPI_HEADER || !f){if(f)fclose(f);say("dbg facetrack: this disk has no id table (tp-ids.lut): type dbg facetrack ID.\n");return 0;}
	base=ftell(f);
	if(!AW_TpIdsOpen(f,base,size,&ids,&places,&maps) || ids<1){fclose(f);say("dbg facetrack: tp-ids.lut is unreadable.\n");return 0;}
	memset(&menu,0,sizeof(menu));menu.f=f;menu.base=base;menu.count=ids;
	if(AW_TpWholeFits(ids*AW_TPI_ID_ROW) && (menu.ids=(unsigned char *)AW_TryMalloc((unsigned long)(ids*AW_TPI_ID_ROW)))){
		if(fseek(f,base+AW_TPI_HEADER,SEEK_SET) || fread(menu.ids,AW_TPI_ID_ROW,(size_t)ids,f)!=(size_t)ids){menu_closed(NULL);return 0;}
	}
	/* each id's kind: its first placement's, the placements read in order (each id's together, in the ids' order) */
	if(!(menu.kinds=(unsigned char *)AW_TryMalloc((unsigned long)ids)) || !(buf=(unsigned char *)AW_TryMalloc(4096))){
		menu_closed(NULL);say("dbg facetrack: not enough memory for the menu: type dbg facetrack ID.\n");return 0;
	}
	at=base+AW_TPI_HEADER+ids*AW_TPI_ID_ROW+maps*AW_TPI_MAP_ROW;
	for(i=0;i<ids;i++){
		long off;
		menu.kinds[i]=0;
		if(!(r=menu_row(i)))continue;
		off=(long)be32(r+AW_TP_ID)*AW_TPI_PLACE_ROW+2;
		if(off<window || off>=window+have){
			window=off;have=places*AW_TPI_PLACE_ROW-off;if(have>4096)have=4096;
			if(have<1 || fseek(f,at+window,SEEK_SET) || fread(buf,1,(size_t)have,f)!=(size_t)have){have=0;continue;}
		}
		menu.kinds[i]=buf[off-window];
	}
	free(buf);
	memset(&s,0,sizeof(s));
	s.title="Face tracking: pick a person, creature or thing";s.count=(int)ids;s.label=menu_label;s.chosen=menu_chosen;
	s.closed=menu_closed;s.category_names=menu_names;s.categories=5;s.category=menu_category;
	s.check="Orbit the head";s.checked=&menu_orbit;s.setting=menu_setting;s.setting_step=menu_step;
	s.help="Space: orbit  </>: distance";
	if(!AW_ListBoxOpen(&s)){menu_closed(NULL);return 0;}
	if(menu.ids){fclose(menu.f);menu.f=NULL;}
	return 1;
}

static void facetrack_command(void){
	const char *words[16];int n;aw_ft_args_t a;
	for(n=0;n+1<Cmd_Argc() && n<16;n++)words[n]=Cmd_Argv(n+1);
	if(!AW_FaceTrackArgs(n,words,&a)){say(USAGE);return;}
	switch(a.command){
	case AW_FT_CMD_MENU:menu_open();return;
	case AW_FT_CMD_OFF:
		if(!ft.stage){say("Face tracking is off.\n");return;}
		end_track("dbg facetrack off",1);return;
	case AW_FT_CMD_STATUS:status();return;
	case AW_FT_CMD_ORBIT:case AW_FT_CMD_FRONT:
		if(ft.stage!=FT_TRACK && ft.stage!=FT_TRAVEL){say("Face tracking is off: dbg facetrack ID%s starts it.\n",a.orbit?" orbit":"");return;}
		set_orbit(a.command==AW_FT_CMD_ORBIT);return;
	default:
		if(AW_SceneTpHold("aw_facetrack"))return;   /* a load runs: held and run once it has arrived, as dbg tp */
		AW_DebugUse(AW_DEBUG_USE_TELEPORT);	/* SAVE-ANCESTRY-75: the debug-use mark: it travels to the one it tracks */
		start(&a);
	}
}
/* a load places the player: the camera ends without the way back */
static void (*load_before)(void);
static void load_started(void){
	if(ft.stage)end_track("a saved game loads",0);
	if(load_before)load_before();
}
static void facetrack_reset(int new_game){
	(void)new_game;
	if(ft.camera && AW_ViewCameraMove()==AW_VIEW_CAM_FIXED)AW_ViewOrbitEnd(0);
	if(ft.stage && !ft.start.photo)AW_PhotoModeSetCamera(0);
	if(ft.fov_set)Cvar_SetValue("fov",ft.fov_back);
	idle();
}
static unsigned long facetrack_digest(void){return AW_ResetHash(AW_RESET_SEED,&ft.stage,sizeof(ft.stage));}
void AW_FaceTrackInit(void){
	Cvar_RegisterVariable(&hint_cvar);
	Cmd_AddCommand("aw_facetrack",facetrack_command);
	AW_ResetRegister("dbg facetrack",facetrack_reset,facetrack_digest);
	if(aw_save_load_started!=load_started){load_before=aw_save_load_started;aw_save_load_started=load_started;}
}
