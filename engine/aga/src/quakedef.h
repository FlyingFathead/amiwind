/*
Copyright (C) 1996-1997 Id Software, Inc.

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation; either version 2
of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

See the GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program; if not, write to the Free Software
Foundation, Inc., 59 Temple Place - Suite 330, Boston, MA  02111-1307, USA.

*/
// quakedef.h -- primary header for client

//#define	GLTEST			// experimental stuff

#define	QUAKE_GAME			// as opposed to utilities

#define	VERSION				1.09
// AmiWind: the version as text for the console lines, no float formatting (ENGINE-FPU-UNIMPL-31)
#define	AW_STRINGIFY(x)		#x
#define	AMIQUAKE_VERSION_LINE_OF(v)	"AmiQuake: VERSION " AW_STRINGIFY (v)
// AmiWind: the console line under the version lines (owner, 11 October 2026)
#define	AW_CONSOLE_HELP_LINE	"Type: \"dbg help\" for help."
#define	GLQUAKE_VERSION		1.00
#define	D3DQUAKE_VERSION	0.01
#define	WINQUAKE_VERSION	0.996
#define	LINUX_VERSION		1.30
#define	X11_VERSION			1.10

//define	PARANOID			// speed sapping error checking

#ifdef QUAKE2
#define	GAMENAME	"id1"		// directory to look in by default
#else
#define	GAMENAME	"id1"
#endif

/* Inspected Hlaalu stair ramps reach normal Z=0.69766 (~45.76 degrees). */
#define AW_WALKABLE_Z 0.69f
/* Step rules (docs/STEP_MOVEMENT.md, STEP-MOVEMENT-OPENMW-RULES-48): aw_step_rules 1 makes the walking player step
 * and stand by Morrowind's rules as OpenMW states them; 0 (default) keeps the Quake rules above. OpenMW's walkable
 * slope: normal z over cos 46 degrees (sMaxSlope 46, strictly greater). aw_step_rules lives in aw_walk.c. */
#define AW_OPENMW_WALKABLE_Z 0.69465837f
#define AW_WALKABLE(nz) (aw_step_rules.value ? (nz) > AW_OPENMW_WALKABLE_Z : (nz) >= AW_WALKABLE_Z)

#include <math.h>
#include <string.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <setjmp.h>

#if defined(AMIGA) || (defined(_WIN32) && !defined(WINDED))

#if defined(_M_IX86)
#define __i386__	1
#endif

void	VID_LockBuffer (void);
void	VID_UnlockBuffer (void);

#else

#define	VID_LockBuffer()
#define	VID_UnlockBuffer()

#endif

#if defined __i386__ // && !defined __sun__
#define id386	1
#else
#define id386	0
#endif

#if id386
#define UNALIGNED_OK	1	// set to 0 if unaligned accesses are not supported
#else
#define UNALIGNED_OK	0
#endif

// !!! if this is changed, it must be changed in d_ifacea.h too !!!
#define CACHE_SIZE	32		// used to align key data structures

#define UNUSED(x)	(x = x)	// for pesky compiler / lint warnings

#define	MINIMUM_MEMORY			0x550000
#define	MINIMUM_MEMORY_LEVELPAK	(MINIMUM_MEMORY + 0x100000)

#define MAX_NUM_ARGVS	50

// up / down
#define	PITCH	0

// left / right
#define	YAW		1

// fall over
#define	ROLL	2


#define	MAX_QPATH		64			// max length of a quake game pathname
#define	MAX_OSPATH		128			// max length of a filesystem pathname

#define	ON_EPSILON		0.1			// point on plane side epsilon

#define MAX_MSGLEN 16380 /* Dense static foliage sign-on; loopback needs four extra bytes. */
#define	MAX_DATAGRAM	1024		// max length of unreliable message

//
// per-level limits
//
#define	MAX_EDICTS		600			// FIXME: ouch! ouch! ouch!
#define	MAX_LIGHTSTYLES	64
/* MAX_MODELS: model precaches per map (ENGINE-MODEL-TABLE-58). A model index travels as a short
 * (protocol.h MSG_WriteModel), so raising it is this one line, up to 65535. */
#define	MAX_MODELS		512
#define	MAX_SOUNDS		256			// sent over the net as bytes, so it cannot be blindly increased

#define	SAVEGAME_COMMENT_LENGTH	39

#define	MAX_STYLESTRING	64

//
// stats are integers communicated to the client by the server
//
#define	MAX_CL_STATS		32
#define	STAT_HEALTH			0
#define	STAT_FRAGS			1
#define	STAT_WEAPON			2
#define	STAT_AMMO			3
#define	STAT_ARMOR			4
#define	STAT_WEAPONFRAME	5
#define	STAT_SHELLS			6
#define	STAT_NAILS			7
#define	STAT_ROCKETS		8
#define	STAT_CELLS			9
#define	STAT_ACTIVEWEAPON	10
#define	STAT_TOTALSECRETS	11
#define	STAT_TOTALMONSTERS	12
#define	STAT_SECRETS		13		// bumped on client side by svc_foundsecret
#define	STAT_MONSTERS		14		// bumped by svc_killedmonster

// stock defines

#define	IT_SHOTGUN				1
#define	IT_SUPER_SHOTGUN		2
#define	IT_NAILGUN				4
#define	IT_SUPER_NAILGUN		8
#define	IT_GRENADE_LAUNCHER		16
#define	IT_ROCKET_LAUNCHER		32
#define	IT_LIGHTNING			64
#define IT_SUPER_LIGHTNING      128
#define IT_SHELLS               256
#define IT_NAILS                512
#define IT_ROCKETS              1024
#define IT_CELLS                2048
#define IT_AXE                  4096
#define IT_ARMOR1               8192
#define IT_ARMOR2               16384
#define IT_ARMOR3               32768
#define IT_SUPERHEALTH          65536
#define IT_KEY1                 131072
#define IT_KEY2                 262144
#define	IT_INVISIBILITY			524288
#define	IT_INVULNERABILITY		1048576
#define	IT_SUIT					2097152
#define	IT_QUAD					4194304
#define IT_SIGIL1               (1<<28)
#define IT_SIGIL2               (1<<29)
#define IT_SIGIL3               (1<<30)
#define IT_SIGIL4               (1<<31)

//===========================================
//rogue changed and added defines

#define RIT_SHELLS              128
#define RIT_NAILS               256
#define RIT_ROCKETS             512
#define RIT_CELLS               1024
#define RIT_AXE                 2048
#define RIT_LAVA_NAILGUN        4096
#define RIT_LAVA_SUPER_NAILGUN  8192
#define RIT_MULTI_GRENADE       16384
#define RIT_MULTI_ROCKET        32768
#define RIT_PLASMA_GUN          65536
#define RIT_ARMOR1              8388608
#define RIT_ARMOR2              16777216
#define RIT_ARMOR3              33554432
#define RIT_LAVA_NAILS          67108864
#define RIT_PLASMA_AMMO         134217728
#define RIT_MULTI_ROCKETS       268435456
#define RIT_SHIELD              536870912
#define RIT_ANTIGRAV            1073741824
#define RIT_SUPERHEALTH         2147483648

//MED 01/04/97 added hipnotic defines
//===========================================
//hipnotic added defines
#define HIT_PROXIMITY_GUN_BIT 16
#define HIT_MJOLNIR_BIT       7
#define HIT_LASER_CANNON_BIT  23
#define HIT_PROXIMITY_GUN   (1<<HIT_PROXIMITY_GUN_BIT)
#define HIT_MJOLNIR         (1<<HIT_MJOLNIR_BIT)
#define HIT_LASER_CANNON    (1<<HIT_LASER_CANNON_BIT)
#define HIT_WETSUIT         (1<<(23+2))
#define HIT_EMPATHY_SHIELDS (1<<(23+3))

//===========================================

#define	MAX_SCOREBOARD		16
#define	MAX_SCOREBOARDNAME	32

#define	SOUND_CHANNELS		8

// This makes anyone on id's net privileged
// Use for multiplayer testing only - VERY dangerous!!!
// #define IDGODS

#include "common.h"
#include "bspfile.h"
#include "vid.h"
#include "sys.h"
#include "zone.h"
#include "mathlib.h"

typedef struct
{
    vec3_t	origin;
    vec3_t	angles;
    int		modelindex;
    int		frame;
    int		colormap;
    int		skin;
    int		effects;
} entity_state_t;


#include "wad.h"
#include "draw.h"
#include "cvar.h"
#include "screen.h"
#include "net.h"
#include "protocol.h"
#include "cmd.h"
#include "sbar.h"
#include "sound.h"
#include "render.h"
#include "client.h"
#include "progs.h"
#include "server.h"

#ifdef GLQUAKE
#include "gl_model.h"
#else
#include "model.h"
#include "d_iface.h"
#endif

#include "input.h"
#include "world.h"
#include "keys.h"
#include "console.h"
#include "view.h"
#include "menu.h"
#include "crc.h"
#include "cdaudio.h"

#ifdef GLQUAKE
#include "glquake.h"
#endif

//=============================================================================

// the host system specifies the base of the directory tree, the
// command line parms passed to the program, and the amount of memory
// available for the program to use

typedef struct
{
    char	*basedir;
    char	*cachedir;		// for development over ISDN lines
    int		argc;
    char	**argv;
    void	*membase;
    int		memsize;
} quakeparms_t;


//=============================================================================



extern qboolean noclip_anglehack;


//
// host
//
extern	quakeparms_t host_parms;

extern	cvar_t		sys_ticrate;
extern	cvar_t		sys_nostdout;
extern	cvar_t		developer;
extern	cvar_t		aw_step_rules;	/* aw_walk.c: AW_WALKABLE, the step rules (docs/STEP_MOVEMENT.md) */

extern	qboolean	host_initialized;		// true if into command execution
extern	double		host_frametime;
extern	byte		*host_basepal;
extern	byte		*host_colormap;
extern	int			host_framecount;	// incremented every frame, never reset
extern	double		realtime;			// not bounded in any way, changed at
                                        // start of every frame, never reset

void Host_ClearMemory (void);
void Host_ServerFrame (void);
void Host_InitCommands (void);
void Host_Init (quakeparms_t *parms);
void Host_Shutdown(void);
void Host_Error (char *error, ...) __attribute__((format(printf, 1, 2)));
void Host_EndGame (char *message, ...) __attribute__((format(printf, 1, 2)));
void Host_Frame (float time);
void Host_Quit_f (void);
void Host_ClientCommands (char *fmt, ...) __attribute__((format(printf, 1, 2)));
void Host_ShutdownServer (qboolean crash);

extern qboolean		msg_suppress_1;		// suppresses resolution and cache size console output
                                        //  an fullscreen DIB focus gain/loss
extern int			current_skill;		// skill level for currently loaded level (in case
                                        //  the user changes the cvar while the level is
                                        //  running, this reflects the level actually in use)

extern qboolean		isDedicated;

extern int			minimum_memory;

//
// chase
//
extern	cvar_t	chase_active;

void Chase_Init (void);
void Chase_Reset (void);
void Chase_Update (void);

/* AmiWind standalone runtime modules, GPL-2.0-or-later. */
void AW_ProfileFrame(void);
void AW_FpuCountInit(void);
void AW_FpuStatusInit(void);
void AW_FpuStatusFormat(char *out, int size, unsigned attn, const char *library, int version, int revision);
void AW_FpuStatusInit(void);
void AW_FpuStatusFormat(char *out, int size, unsigned attn, const char *library, int version, int revision);
void AW_FpuCountFrame(void);
void AW_ProfileClose(void);
void AW_Mark(int stage);
void AW_EndMark(int stage);
void AW_C2PRows(int rows, int height);
void AW_AudioLate(int missed);
void AW_MusicPaint(portable_samplepair_t *dst,int count);
unsigned long AW_MusicSilentSpans(void);	/* the music blocks that ran dry so far (AUDIO-LOAD-29: per load) */
void AW_MusicLoadPump(void);	/* the music stream's reads go on during a load (aw_music.c; never waits) */
void AW_FogInit(void);
void AW_FogDraw(void);

void AW_PlatformInit(void);
void AW_PlatformClose(void);
void AW_CullBegin(void);
int AW_LargeRoomDistance(void);
int AW_NodeVisible(short *bounds);

void AW_DebugInit(void);
void AW_InputDebugInit(void);
void AW_InputGuardInit(void);
void AW_InputGuardShutdown(void);
extern qboolean noclip_anglehack;
int AW_ModelVisible(vec3_t origin,float radius);
/* aw_fog.c far tests of a brush model pass (aw_cull 2 and up). */
enum {AW_FAR_DRAW,AW_FAR_SKIP,AW_FAR_SIZE,AW_FAR_FACES};
int AW_BrushPassFar(vec3_t origin,float radius,const float *minmaxs);
void AW_FarPassBegin(int result);
void AW_FarDetailSavedBefore(int config_without_setting);
int AW_ConfigWithout(const char *name);
int AW_FogFullDepthValue(int distance);
float AW_SizeCutShare(int preset,float radius);
/* aw_cull (aw_fog.c): the far test 0..7 in its low bits, then the fog rule and
 * whole-structure cuts as switches (CHIM-BRIDGE-POP-PIECES-44). */
#define AW_CULL_TEST 7
#define AW_CULL_FOG_RULE 8
#define AW_CULL_GROUPS 16
#define AW_CULL_ROOM_FOG_OFF 32	/* large rooms: no face cut past the fog (INTERIOR-FAR-BLANK-HEART-64) */
#define AW_CULL_MAX 63
float AW_SizeCutDepthShare(float radius);
void AW_FarGroup(const float *box);
int AW_PassVisible(vec3_t origin,float radius);
extern float aw_far_depth[4],aw_far_down[4],aw_far_view[4],aw_far_detail_pixels;
extern int aw_far_faces;
extern int (*aw_flame_depth_limit)(void);

qboolean AW_FindSafeSpawn(edict_t *,vec3_t,vec3_t);
qboolean AW_PlacePlayer(edict_t *,vec3_t);

void AW_MenuMouse(int dx,int dy);
int AW_DebugCoordsEnabled(void);
int AW_SeaLevelEnabled(void);
void AW_NoclipVelocity(vec3_t view, usercmd_t *cmd, float maximum, vec3_t out);
void AW_NoclipDebugVelocity(vec3_t view,usercmd_t *cmd,float maximum,
                           int fast,int shifted,float shift_scale,vec3_t out);
int AW_DebugOverlaysEnabled(void);
void AW_FpsCorner(void);	/* aw_hud.c: the FPS counter, bottom-left corner of the screen */
void AW_FpsDraw(void);		/* aw_hud.c: dbg fps, every view (HUD-FPS-NEEDS-DBG-HUD-56) */
/* The gameplay recorder (aw_recorder.c, GAME-RECORDER-61, docs/GAME_RECORDER.md): dbg recorder arms it, its key (F7 by
 * default, aw_recorder_key) records from a save taken at the start, dbg recorder play FILE replays. Off: one test per
 * hook and frame. */
void AW_RecorderInit(void);
int AW_RecorderActive(void);		/* recording or playing back (starting included) */
void AW_RecorderFrame(void);		/* host.c, after Host_FilterTime: the frame's length (kept or replayed) */
void AW_RecorderInput(void);		/* host.c, after the input and the remote poll: a replay's keys and lines */
int AW_RecorderKey(int key,int down);	/* keys.c Key_Event first: 1 = taken (the recorder's keys, a replay's live keys) */
int AW_RecorderWaits(void);		/* aw_remote.c: 1 while a long recording's next part loads (a command file waits) */
void AW_RecorderLine(const char *text);	/* aw_remote.c: a remote command file's text, kept with its frame */
void AW_RecorderTyped(const char *line);	/* keys.c, the console's Enter: a macro recording keeps the command as a step */
int AW_RecorderHolds(void);		/* aw_ui.c: 1 while the recorder holds the world (a macro's console, a run's steps) */
int AW_RecorderClock(double *t);	/* aw_ui.c AW_WorldClock: 1 and the recorded frames' game time while it records or plays */
void AW_RecorderMove(usercmd_t *cmd);	/* cl_main.c CL_SendCmd after IN_Move: the move and view kept or replayed */
const char *AW_RecorderSuffix(void);	/* " (RECORDING)", " (PLAYBACK)" or "" */
int AW_RecorderLineShown(void);		/* the pixels the recorder's lines take at the top of the screen (0 none) */
void AW_RecorderDraw(void);		/* screen.c: the version line with the recorder's state, at the top */
/* Photo mode (aw_photo.c): dbg photomode / dbg killhud, dbg crosshair. */
void AW_PhotoInit(void);
int AW_PhotoModeActive(void);
int AW_PhotoModeAvailable(void);
int AW_PhotoModeSet(int on);
int AW_PhotoModeSetQuiet(int on);
void AW_PhotoConfigRestore(void);
void AW_PhotoDraw(void);
int AW_PhotoNoticeShowing(void);
void AW_PhotoConsoleReminder(void);
int AW_PhotoKey(int key);
int AW_CrosshairShown(void);
void AW_CrosshairSet(int on);
/* UI-HUD-TOGGLE-KEY-51: Ctrl+Alt+H / dbg photomode hud; aw_hud_hidden lives in view.c (not saved). */
void AW_HudToggle(void);
extern int aw_hud_hidden;
/* Crosshair colour (shape 0) and shape (shape 1): aw_crosshair_colour / aw_crosshair_shape. */
int AW_CrosshairStyleCount(int shape);
int AW_CrosshairStyle(int shape);
const char *AW_CrosshairStyleName(int shape,int value);
const unsigned char *AW_CrosshairColourRGB(int value);
void AW_CrosshairStyleSet(int shape,int value);
void AW_CrosshairDraw(int x,int y);   /* view.c: the crosshair cell at x,y (centre x+3,y+3), also the Options preview */
/* Mouse sensitivity in tenths (Quake's sensitivity cvar; default 3.0 = 30), dbg sensitivity. */
#define AW_SENSITIVITY_MENU_MIN 5
#define AW_SENSITIVITY_MENU_MAX 100
#define AW_SENSITIVITY_CONSOLE_MIN 1
#define AW_SENSITIVITY_CONSOLE_MAX 200
int AW_SensitivityTenths(void);
void AW_SensitivitySetTenths(int tenths);
void IN_AWClearButtons(void);

void AW_ConsoleInit(void);
void AW_ConsoleSetSmall(int value);
int AW_ConsoleCharWidth(void);
int AW_ConsoleCharHeight(void);
void AW_ConsoleCharacter(int x,int y,int c);
void AW_ConsoleCharacterRed(int x,int y,int c,int red);
int AW_ConsoleTextGlyph(int c);   /* a game text's Windows-1252 character as the console fonts draw it (ASCII) */
void AW_SmallString(int x,int y,const char *text);
void AW_SmallStringColor(int,int,int,const char *,int);
int AW_LightGalleryDraw(void);
extern int con_fullscreen;
int Con_ScrollPage(void);
int Con_ScrollMax(void);
void AW_ConsoleBackground(int lines);
int AW_DebugTranslate(int argc,char **argv,char *out,int capacity);

int AW_Interior(void);
int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region);   /* aw_hud.c: 1 exterior, 2 interior */
int AW_SceneUse(void);
/* Activation (v0.0.51): a script's Activate on a load door of this map; the scripts' take-over of a door's use. */
int AW_SceneActivate(unsigned reference);
extern int (*aw_scene_intercept)(unsigned reference);
/* aw_mwhost.c: 1 when a script has switched the load door REFERENCE off; the use key, the prompt and the map's door
 * markers leave it out (DOOR-LOAD-DISABLED-STILL-USED-68). NULL: every door is on. */
extern int (*aw_scene_door_disabled)(unsigned reference);
int AW_TravelKey(int key);
int AW_TravelDraw(void);
void AW_SceneDraw(void);
void AW_SceneSpawn(edict_t *p);
void AW_SceneSignon(void);
int AW_InteriorPlace(edict_t *p,vec3_t preferred);
int AW_RecoverPlace(edict_t *p,vec3_t preferred);
int AW_Unstuck(edict_t *p);
void AW_SceneInit(void);
void AW_DoorAudioInit(void);
float AW_DoorSound(unsigned reference,int closing);
/* Compiled game scripts (aw_mwhost.c, aw_mwvm.c; docs/MWSCRIPT_BYTECODE.md), experimental: aw_mwscript 0 by default. */
void AW_MwscriptInit(void);
void AW_MwscriptTick(float dt);
/* The actor record behind the scripts (aw_mwhost.c, aw_actorstate.h; docs/ACTOR_STATE.md): opens the actor table of
 * id1/mwscript.awm (1 ready). The hooks the other tables fill: StopCombat (aw_combat.h AW_CombatActorEnd) and
 * AIWander (aw_ambient.h AW_AmbientWander); NULL: the call is logged once and does nothing. The Speed attribute of
 * an actor's record for the ambient walk (aw_ambient_speed_attribute), -1 when it has none. */
int AW_MwscriptActors(void);
struct edict_s;
extern int (*aw_mwscript_combat_end)(struct edict_s *e);
extern int (*aw_mwscript_wander)(struct edict_s *e,int distance,int duration,int hour,const unsigned char idle[8],int repeat);
extern int (*aw_mwscript_travel)(struct edict_s *e,const float to[3]);
/* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: the travel just ordered, its script, the quest that script's run named
 * (topic and journal index; -1 none) and the dialogue result it ran in (its topic and table entry; NULL and -1 none),
 * for its record (aw_ambient.c travel_by; diagnostics only) */
extern void (*aw_mwscript_travel_by)(struct edict_s *e,const char *script,int topic,const char *quest,long index,
                                     const char *dialogue,long entry);
extern int (*aw_mwscript_follow)(struct edict_s *e,struct edict_s *target,float hours,const float *final);
/* AIFollowCell (KIND 3) and AIEscort / AIEscortCell (KIND 2) on the ambient tables (aw_ambient.c AW_AmbientPackage,
 * v0.0.62): POINT the final point or the destination in the map's units; PLACE the room's stable number it holds in, 0
 * none named (the map the call came in), -1 a cell that is no room (follow: never done by position; escort: outdoors) */
extern int (*aw_mwscript_package)(struct edict_s *e,struct edict_s *target,int kind,float hours,const float *point,long place);
/* The player's followers going through a door with the player (aw_ambient.c AW_AmbientFollowersOf): up to MAX
 * edicts into OUT, each one's package kept to be applied where it arrives; the count */
extern int (*aw_mwscript_followers)(struct edict_s *player,struct edict_s **out,int max);
/* aw_scene.c: a door, travel or region crossing is about to load the next map (LEAVE 1) / the player was placed there
 * (LEAVE 0); aw_mwhost.c carries the followers through (v0.0.62) */
extern void (*aw_scene_followers)(struct edict_s *player,int leave);
/* aw_scene.c: the map a door, travel or region crossing is loading (from the leave until the player is placed), NULL
 * none (the followers' stayoutside, aw_ambient.c AW_AmbientFollowersOf) */
const char *AW_SceneLoadTarget(void);
/* aw_mwhost.c: actor E's script local NAME, read only (no script runs): 1 found (*VALUE; a float local truncated, as
 * OpenMW Locals::getIntVar reads it), 0 E has no script or its script no such local, -1 the file's variable names
 * cannot be read (aw_ambient.c defines it; NULL none set) */
extern int (*aw_ambient_script_local)(struct edict_s *e,const char *name,long *value);
extern int (*aw_mwscript_packages_export)(unsigned char *out,int capacity);   /* aw_ambient.c: saved travel/follow */
extern int (*aw_mwscript_packages_import)(const unsigned char *data,int bytes);   /* the ambient tables' AITravel (aw_mwhost.c) */
extern int (*aw_mwscript_ai_package)(struct edict_s *e,int *done);   /* the ambient tables' AI package (aw_mwhost.c) */
/* DIALOGUE-AGGRO-62: the Fight actor E has now (a script's or an answer's SetFight / ModFight), -1 when it has no live
 * record: the ambient aggression reads it instead of the record's (aw_mwhost.c sets it; NULL: the record's) */
extern int (*aw_ambient_fight_now)(struct edict_s *e);
int AW_MwscriptSpeedAttribute(struct edict_s *e);
int AW_MwscriptForcedRun(struct edict_s *e);   /* a script's ForceRun on the actor (v0.0.63, MWSCRIPT-GAPS-63) */
/* Object state the scripts set (aw_mwhost.c): 1 when Disable hid the placement REFERENCE; its lock level, or
 * ORIGINAL when no script set one (0 unlocked .. 100). */
int AW_ObjectDisabled(unsigned int reference);
/* PICKUP-PLACED-58: the player takes the placed item REFERENCE (STOLEN 1: it had an owner, kept for CRIME-59): it is
 * disabled (saved with the object state) and hidden, its edict or its CHIM room placements; 0 when nothing of it is
 * on this map to hide (an exterior CHIM static: not yet). */
int AW_ObjectTake(unsigned int reference,int stolen);
int AW_PlacedActivate(unsigned reference);   /* aw_inventory.c: a script's Activate on a placed item; 1 used */
int AW_ContainerActivate(unsigned reference);   /* aw_inventory.c: a script's Activate on a container; 1 used */
int AW_CorpseActivate(struct edict_s *e,unsigned reference);   /* aw_corpse.c: a script's Activate on a dead actor */
extern int (*aw_inventory_intercept)(unsigned reference);   /* aw_inventory.c; aw_mwhost.c sets it */
int ChimRoom_Hide(unsigned reference,int hide);   /* chim/chim_room.c: a room's placements of REFERENCE out (1) or back */
int ChimRoom_Has(unsigned reference);             /* chim/chim_room.c: the loaded room's drawn placements of REFERENCE */
void AW_MwscriptRoomShift(float shift[3]);
int AW_MwscriptEdictDead(edict_t *e);   /* the actor's record or body says dead (never the edict's health alone) */
void AW_MwscriptGameUnits(const float local[3],float out[3]);
int AW_MwscriptAfterCensus(void);   /* aw_mwhost.c: start AW_AfterCensus on the next tick (DBG-HORS-AFTER-CENSUS-67) */
/* DBG-AW-ENDGAME-START-72 ('dbg aw nerevarine'): aw_mwhost.c starts AW_EndgameStart on the next tick and then puts the
 * endgame's gear on as the inventory window does (0: no such script on this disk); aw_levelup.c gives the new character
 * the sheet of a strong endgame character at LEVEL (0: not given) */
int AW_MwscriptEndgameStart(void);
int AW_LevelupEndgame(int level);
int AW_ObjectLockLevel(unsigned int reference,int original);
int AW_MusicScriptTrack(int track);
int AW_MusicTrackByName(const char *path);   /* aw_music.c: a music file's soundtrack number by its stem, -1 none */
void AW_SceneTick(void);
void AW_SceneryClear(void);
void AW_SceneryBegin(const char *entities);
int AW_SceneryCapture(edict_t *e);
void AW_SceneryLink(void);
void AW_SceneryClip(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,trace_t *best);
trace_t SV_ClipMoveToEntity(edict_t *,vec3_t,vec3_t,vec3_t,vec3_t);
void AW_MusicSceneEvent(const char *why);
void AW_MusicPlayBegins(void);   /* the title music ends when play begins (COMBAT-MUSIC-PLAYGROUND-SILENT-69) */
int AW_MusicStartTrack(int id);
void AW_MusicTitle(void);
void AW_MusicTitleAfter(double seconds);
void AW_MusicHold(void);
/* aw_music.c: the custom OST player (CUSTOM-OST-SLOT-53): hold the playlist (silence), play the custom track (its id
 * or -1: none built in, music off), stop (the playlist back), what custom track is playing (-1 none). */
void AW_MusicCustomHold(void);
int AW_MusicCustomPlay(void);
void AW_MusicCustomStop(void);
int AW_MusicCustomPlaying(void);

#ifndef AMIWIND_SPRITE_HANDS
#define AMIWIND_SPRITE_HANDS 0
#endif
void AW_HandSpritesInit(void);
void AW_HandSpritesDraw(void);
void AW_GuardTorchInit(void);
void AW_GuardTorchLoadAssets(const byte *torch);
void AW_GuardTorchUpdate(void);
void AW_NpcPartsSet(int on);     /* aw_npc_parts.c: residents drawn from parts (NPC-PARTS-RUNTIME-59); dbg camera npcs */
void AW_NpcPartsStatus(void);
void AW_NpcPartsReset(void);
void AW_NpcPartsUpdate(void);
void AW_NpcPartsCell(int cx,int cy,int in);   /* aw_actors.c: a cell's recipe table in (1) or out (0) with its actors */
void AW_NpcPartsRoom(const char *map);        /* aw_actors.c: a room's recipe table on entering it */
void AW_NpcPartsInit(void);                   /* aw_debug.c: aw_npc_tables_areas (NPC-RECIPES-PER-AREA-59) */
void AW_GuardTorchDraw(void);
void AW_StaticFlamesDraw(void);
/* One placed static flame (aw_flame entity); shape: size, rise, spread (0 = legacy); reference: the placement it
 * burns on ("aw_ref", 0 none: an older map or a fixed fire), TAKEN-LIGHT-FLAME-STAYS-60. */
typedef struct {vec3_t origin;float scale,shape[3];unsigned reference;int ordinal,named;} aw_static_flame_t;
/* TAKEN-LIGHT-FLAME-61: the area records' effect links (aw_inventory.c AW_AreaEffectsApply, tools/effect_links.py):
 * the reference of a frame map's aw_flame row ORDINAL (aw_guard_torch.c), of a night lamp row (aw_lamps.c), and the
 * CHIM exterior placements of a reference hidden (GONE 1) or back (0) (chim/chim_chunks.c, a bit per placement of the
 * loaded frame: 0 when the id is of no loaded frame, CHIM-GONE-LIST-64-CAP-68); every piece of a reference at once
 * (AW_AreaEffectHide: the pieces named). */
void AW_StaticFlameLink(model_t *world,int ordinal,unsigned reference);
void AW_LampLink(unsigned row,unsigned reference);
extern int (*aw_lamp_gone)(unsigned int reference);
int ChimChunks_GonePid(unsigned pid,int gone);
int AW_AreaEffectHide(unsigned reference,int hide);
void AW_AreaEffectsApply(void);
/* the hash the 'F' links name a frame map by: its file stem ("maps/vivec_city-chim.chim" -> "vivec_city-chim") */
unsigned long AW_AreaMapHash(const char *path);
int AW_StaticFlamesPick(const aw_static_flame_t *flames,int count,int nearest,int *chosen);
void AW_StaticFlamesWindowCounts(unsigned long *counts);
const aw_static_flame_t *AW_StaticFlamesList(int *count);   /* the flames a frame draws from */   /* FIREPIT-FLAMES-62: six counters, aw_guard_torch.c */
/* aw_mwhost.c sets it (AW_ObjectDisabled): 1 when the flame's placement was taken or disabled, so its flame is not
 * drawn (aw_guard_torch.c). NULL: every flame burns. */
extern int (*aw_static_flame_gone)(unsigned int reference);
void AW_EmberSpawn(const vec3_t org,float spread,float rise);
entity_t *AW_GuardTorchEntity(entity_t *entity);
void AW_TorchInit(void);
float AW_TorchLightRadius(void);
int AW_TorchFlameCoreColor(void);
byte AW_TorchFlameColor(byte original,int texel,float age,int core);
void AW_TorchUpdate(void);
void AW_TorchDraw(void);
void AW_HeldLightDraw(void);   /* aw_torch.h: a held light's first-person flames (HELD-LIGHT-OWN-MODEL-61) */
void AW_TorchLoadAssets(void);
void AW_TorchViewModel(void);
int AW_TorchFrame(void);
double AW_TorchAnimationTime(void);
void AW_TorchRestoreAnimation(double time);
void AW_TorchResetAnimation(void);
int AW_TorchEquipped(void);
int AW_TorchAssetsValidate(const byte *p,int size);
int AW_HandSpritesValidate(byte *data,unsigned long bytes);

/* Original-style private-asset UI, independent of the console. */
void AW_UIInit(void);
int AW_ModalWorldFrozen(void);
extern int (*aw_death_prompt_active)(void); /* aw_view: finished death animation, choice still open */
int AW_ModalWorldHidden(void);
extern int (*aw_menu_fullscreen)(void);   /* aw_menu.c: the full-screen Options panel is open */
extern int (*aw_ui_dialogue_backdrop)(void);   /* aw_dialwin.c: the dialogue window is open (black backdrop, no HUD) */
extern int aw_ui_over_window;   /* screen.c: the messages are drawn over a window (aw_ui.c AW_UIDraw) */
int AW_ModalBlackBackground(void);
int AW_UIMode(void);
void AW_SceneCancelTransition(void);
void AW_SceneLoadFailed(const char *why);
void AW_SceneHostError(const char *why);   /* host.c Host_Error: a load in flight goes back, an error in play reloads */
void AW_LoadFailInit(void);             /* aw_loadfail.c */
void AW_CensusInit(void);               /* aw_census.c: dbg memcensus (a measuring build counts) */
int AW_SceneLoadBoxTake(void);          /* aw_scene.c, for aw_loadfail.c */
const char *AW_SceneLoadBoxText(void);
const char *AW_SceneLoadNoticeText(void);   /* the load menu's notice when there is no place to stay */
void AW_SceneLoadReset(void);
extern void (*aw_loadfail_tick)(void);
/* SCENE-LOAD-FAIL-FALLBACK-67 (aw_scene.c): Host_Map_f starts a map load (in flight until it spawns or fails) */
void AW_SceneMapBegin(const char *name);
int AW_SceneLoadInFlight(void);
/* aw_loadfail.c, for Host_Map_f: dbg loadfail N KIND armed inside the real load (1), the hang kind (1 once), and the
 * kind of a map that did not spawn (not found, not on this disk, or why) */
int AW_LoadFailTestArm(void);
int AW_LoadFailTestHang(void);
void AW_LoadFailSpawn(const char *name);
/* zone.c: an allocation that fails (the arena, the block's name, bytes needed and free); aw_loadfail.c sets it: during
 * a map load it ends the load (Host_Error, the way back), else it returns and the allocator stops the game as before */
extern void (*aw_alloc_failed)(const char *arena,const char *name,long need,long have);
extern int aw_hunk_fail_test;                  /* zone.c: the next Hunk allocation fails (dbg loadfail N memory) */
/* zone.c, at the fatal path's heap audit (Sys_Error); aw_loadfail.c sets it: during a map load a map whose decode
 * stopped ends that load (Host_Error, the way back), else it returns and the game stops as before */
extern void (*aw_fatal_hook)(void);
/* model.c AW_MapFailure: the map decode a fatal error stopped (0 none), its file, size, the lump being decoded and
 * where it starts, the bytes a section needed, the loader's message; it leaves the loader as after a finished load */
enum {AW_MAPFAIL_NONE,AW_MAPFAIL_HEADER,AW_MAPFAIL_SHORT,AW_MAPFAIL_LUMP,AW_MAPFAIL_DATA,AW_MAPFAIL_MEMORY};
typedef struct {char file[MAX_QPATH],why[128];long bytes,offset,need;int lump;} aw_mapfail_t;
int AW_MapFailure(aw_mapfail_t *out);
extern char aw_spawn_why[160];                /* sv_main.c: why the last SV_SpawnServer did not spawn */
extern void (*aw_game_reset)(int new_game);   /* aw_intro.c; aw_loadfail.c sets it (the reset registry, aw_reset.h) */
void AW_ResetBootMark(void);                  /* aw_loadfail.c, at the end of the start-up (host.c) */
void AW_MwscriptNewGameReset(void);           /* aw_mwhost.c: the scripts' whole session reset (NEWGAME-STATE-RESET-62) */
unsigned long AW_MwscriptDigest(void);
void AW_MovieRestartLogo(void);
void AW_MsgBoxClear(void);
int AW_ConsolePagerKey(int key);
int AW_ConsolePageRows(void);
extern int (*aw_console_pager_key)(int key);   /* keys.c; aw_console.c sets it */
int AW_MsgBoxMouse(int dx,int dy);      /* aw_msgbox.c: 1 = a box with buttons took the move */
int AW_ViewDeathMouse(int dx,int dy);   /* aw_view.c: 1 = the death box took the move */
extern int (*aw_msgbox_mouse)(int dx,int dy);   /* in_amiga.c; aw_msgbox.c sets it at the first box */
extern int (*aw_death_mouse)(int dx,int dy);    /* in_amiga.c; aw_view.c sets it */
extern cvar_t aw_load_fail_test;
void AW_ModalFrame(void);
int AW_UIValidateFont(const byte *,int);
int AW_UIBackground(void);
int AW_MenuFrontEnd(void);
/* aw_menu.c (DBG-NEWGAME-MAINMENU-ALIASES-77): dbg menurows, dbg menu pick LABEL and dbg exitmenu, WHAT "menurows", "pick"
 * or "exitmenu" (aw_winkeys.c routes the words) */
void AW_MenuScriptWords(const char *what,const char *label);
byte *AW_UIMenuPalette(void);
int AW_UIColor(int,int,int);
/* aw_ui.c: the original map arrow (16x16 in gfx/ui.awu, rows 64 bytes apart, 255 clear), NULL when absent. */
const byte *AW_UIMapArrow(void);
/* aw_ui.c (CURSOR-MW-58): the mouse cursor. aw_cursor_type 2 (default) = Morrowind's own (gfx/cursor.awc, from
 * textures/tx_cursor.dds), 1 = AmiWind's drawn cursor. AW_UICursor draws Morrowind's with its tip at x,y and returns 1;
 * 0 when type 1 is chosen or the image has no gfx/cursor.awc: the caller draws its own cursor. */
int AW_UICursor(int x,int y);
int AW_UICursorType(void);
void AW_UICursorTypeSet(int type);
int AW_UICursorAvailable(void);
void AW_UIFill(int,int,int,int,int);
void AW_UIScrollbar(int,int,int,int,int,int);
int AW_UIScrollHit(int,int,int,int,int,int,int,int);
void AW_UIBox(int,int,int,int);
void AW_UIHudPlaceholders(int y,int channels);   /* the interim weapon/magic marks */
extern int (*aw_hud_item_boxes)(int y,int channels);   /* aw_icons.c: the original boxes */
void AW_IconsInit(void);
void AW_UIFrame(int,int,int,int);
void AW_UIOuterFrame(void);
int AW_UIFrameEnabled(void);
void AW_UIFrameToggle(void);
void AW_UIText(int,int,const char *,int);
extern void (*aw_hud_compass_draw)(void);   /* aw_ui.c; set by aw_worldui.c (NAV-HOT-MARKER-COMPASS-66) */
void AW_UITextBox(int,int,int,int,const char *,int);
void AW_UITextCentred(int,int,int,int,const char *,int);   /* centred by painted bounds */
extern int (*aw_title_bar)(int x,int y,int w,const char *title);   /* aw_icons.c: the original title bar */
/* aw_icons.c: the same bar with its black plaque only (*PLAQUE_W wide, its left edge into *PLAQUE_X), for a title the
 * caller draws itself (the map's title in the console glyphs, MAP-VERSION-2-DEFAULT-68); 0 without the art */
extern int (*aw_title_plaque)(int x,int y,int w,int *plaque_x,int *plaque_w);
extern const char *(*aw_hand_to_hand_name)(void);   /* aw_icons.c: GMST sSkillHandtohand */
extern int (*aw_inventory_row_icon)(int slot,const char *id,int equipped,int x,int y);   /* aw_icons.c */
int AW_UILogo(int,int);
void AW_UILoading(void);
void AW_UIRoomRefused(const char *first,const char *second);
int AW_SceneRoomFastMb(const char *target);
int AW_SceneFrameFastMb(const char *target);
int AW_SceneRoomRefused(void);
extern int aw_godmode_kept;   /* GODMODE-LAVA-DEATH-62: dbg god / tgm kept across map changes (aw_scene.c) */
int AW_SceneRoomRefuse(const char *target);
int AW_SceneFrameRefuse(edict_t *p,const char *target);   /* aw_scene.c: a marked CHIM frame refused on less RAM */
int AW_SceneEntryRefuse(const char *target,const float *point,int to_menu);   /* CHIM-32MB-SAVE-ENTRY-48 */
int AW_SceneSaveEntryRefuse(const char *scene,const float *position);
int AW_SceneMapRefuse(const char *name);
extern long aw_fast_ram_found_mb;
int AW_LoadingScreen(void);
typedef enum { AW_LOADING_NORMAL, AW_LOADING_BLANK, AW_LOADING_FROZEN } aw_loading_style_t;
void AW_SetNextLoadingStyle(aw_loading_style_t);
void AW_SetNextLoadingDelay(void);
int AW_LoadingDelayed(void);
int AW_LoadingDelayExpired(void);
void AW_BeginLoadingStyle(void);
void AW_EndLoadingStyle(void);
int AW_LoadingFrozen(void);
int AW_RegionLoadingFrozen(void);
void AW_RegionLoadingToggle(void);
extern qboolean aw_loading_music;
extern void (*aw_load_audio_tick)(void);
extern const char *aw_load_phase;	/* the map load step now running (snd_dma.c; AUDIO-LOAD-29) */
void S_LoadingMark(void);		/* a frame step reached: one line in the load's gap trace */
void S_LoadingUpdate(void);
int AW_UIWidth(const char *);
int AW_UIHeight(void);
const char *AW_UILine(const char *,int,char *,int);
void AW_UISubtitle(const char *,const char *,double);
/* A notice the next lines do not replace for HOLD seconds (they wait and follow it): the skill-raise line. */
void AW_UIHeldNotice(const char *text,double duration,double hold);
int AW_UISubtitleIs(const char *text);
void AW_UIPickupNotice(const char *text,double duration);
/* PICKUP-NAME-ONLY-BOX-67: "Picked up NAME." / "Picked up COUNT NAME." (aw_pickup_message 1, the default; 0 none) */
void AW_UIPickupTaken(const char *name,int count,double duration);
/* DROP-NAME-ONLY-BOX-78: "Dropped NAME." / "Dropped COUNT NAME." (the same setting) */
void AW_UIDropped(const char *name,int count,double duration);
void AW_UICenterMessage(const char *);
void AW_UIDraw(void);
int AW_UIDialogueMethod(void);
int AW_UISpeakerAtRight(void);
int AW_UIVoiceNames(void);
int AW_UIVoiceStyle(void);
int AW_UIVoiceAimOnly(void);
void AW_UIVoiceNamesToggle(void);
void AW_UIDialogueCycle(int step);
int AW_UITextBoxType(void);
void AW_UITextBoxTypeSet(int type);
int AW_DialTopicColours(void);          /* aw_dialwin.c: OpenMW's topic colours on (TOPIC-COLOURS-62) */
void AW_DialTopicColoursToggle(void);
void AW_UIVoiceSubtitle(const char *name,const char *text,double duration);
void AW_UIArenaSubtitle(const char *name,const char *text,double duration);
#define AW_UI_THIN_LINE 1
void AW_UIThinInner(int x,int y,int w,int h,int *ix,int *iy,int *iw,int *ih);
void AW_UIThinBox(int x,int y,int w,int h,int lit);
void AW_UIButton(int x,int y,int w,int h,const char *text,int lit,int colour);   /* the house button style (UI-THIN-BUTTON-62) */
/* the same with the keyboard focus shown as the menus' rows show it (RACE-MENU-OK-HIGHLIGHT-65) */
void AW_UIButtonFocus(int x,int y,int w,int h,const char *text,int focused,int colour);
/* UI-TEXT-FIT-ALL-BOXES-73: the same with the label in the console glyphs, broken at its spaces when it is wider than the
 * button (a row aw_layout.c AW_LayoutBoxFit laid out SMALL) */
void AW_UIButtonSmall(int x,int y,int w,int h,const char *text,int lit,int colour);
/* UI-OK-BUTTON-THIN-FRAME-67: 1 when buttons get the regular thick frame (aw_ui_button_frame, the default), 0 the thin
 * outline; the text area inside the button's frame, whichever is set */
int AW_UIButtonThick(void);
void AW_UIButtonInner(int x,int y,int w,int h,int *ix,int *iy,int *iw,int *ih);
int AW_SceneUIOption(int option,int change);   /* 0 aimed NPC names, 1 NPC place, 2 object place, 3 name labels (1 AmiWind, 0 Morrowind) */
int AW_SceneNameLabelsAmiWind(void);          /* INFO-BOX-TEXT-CUT-62: 1 = no box over the view (the default) */
#define AW_FOCUS_ROWS 12
#define AW_FOCUS_ROW_CHARS 96
/* The Morrowind name box's text rows, wrapped at max_width in the font the box is drawn with; returns the row count
 * and the box width (the widest row plus the padding) in *box_w. Nothing is cut: a word wider than a row splits. */
int AW_UIFocusLayout(const char *name,const char *line2,const char *line3,int max_width,char rows[][AW_FOCUS_ROW_CHARS],int *box_w);
void AW_UITargetName(const char *name);
void AW_UIObjectName(const char *name,int style);
void AW_UIFocusBox(const char *name,const char *line2,const char *line3,int owned);
int AW_IntroPromptActive(void);
const char *AW_SceneTargetName(void);
edict_t *AW_NPCTarget(edict_t *player,vec3_t angles);
edict_t *AW_NPCTargetReach(edict_t *player,vec3_t angles,float reach);
/* FOCUS-NPC-OVERRIDES-ITEM-62: the actor the use key acts on, NULL when an item or plant is aimed at before him or
 * inside his box (aw_activate.h, aw_scene.c) */
edict_t *AW_ActivateActor(edict_t *player,vec3_t angles);
int AW_NPCFloor(edict_t *actor);
int AW_NPCFloorRetry(void);
int AW_AliasBudgetAllows(int vertices,int triangles);
int AW_AliasExceptionAllows(const char *name,int vertices,int triangles,const byte *raw,int bytes);
unsigned int AW_AliasCrcAdd(unsigned int crc,const byte *raw,size_t n);
int AW_AliasExceptionMatches(const char *name,int vertices,int triangles,int bytes,unsigned long crc);
/* The alias stream reader's ordinary vertex bound (the original 2,000); an extended model up to MAXALIASVERTS
 * (r_local.h: 3,072) needs its byte-matching model-budgets.txt line, as in the generic loader. */
#define AW_ALIAS_NORMAL_VERTS	2000
int AW_GalleryActive(void);
int AW_GalleryOmitted(void);
/* Quick test builds (tools/build.py --exclude): id1/excluded-content.txt, aw_excluded.c. */
int AW_ContentExcluded(const char *group);
const char *AW_ContentExcludedNotice(const char *group);
int AW_ContentExcludedSay(const char *group,int always);
void AW_ContentExcludedStartup(void);
void AW_ExcludedReset(void);
int AW_TorchTestActive(void);
/* LIGHTTEST-MAP-67 (aw_gallery.c): the light test corridor (maps/lighttest.bsp) is the scene; entering it captures the
 * game as the torch test does (1 = on its way), leaving it returns to the captured scene; center = back to its west
 * end, facing along it */
int AW_LightTestActive(void);
int AW_GalleryLightTestEnter(void);
void AW_GalleryLightTestLeave(void);
void AW_GalleryLightTestCenter(void);
int AW_DebugTestInputActive(void);
int AW_GalleryModal(void);
void AW_GalleryMouse(int dx,int dy);
void AW_GalleryInit(void);
void AW_GalleryEntities(void);
void AW_GallerySpawn(edict_t *player);
int AW_GalleryKey(int key,int down,int shift,int control);
void AW_GalleryDraw(void);
void AW_GalleryFrame(void);   /* every frame, drawn or not (screen.c): the v2 turntable (NPCGALLERY-ORBIT-HOTKEY-70) */
void AW_SweepInit(void);   /* dbg sweep (aw_sweep.c, ENTITY-SWEEP-AB) */
void AW_StreamInit(void);
int AW_StreamOption(int,int);
float AW_StreamLookahead(void);
void AW_StreamTransitionBegin(void);
void AW_StreamTransitionReady(void);
void AW_StreamPresented(void);
int AW_CellChangeMethod(void);
void AW_StreamTick(const char *next);
void AW_StreamLoadBegin(const char *name);
void AW_StreamLoadEnd(const char *name,double world,double actors,double total);
void AW_UIHud(void);
void AW_UIBar(int,int,int,int,int,float);

int AW_SpeechValidate(const byte *p,int n);
void AW_SpeechStart(int entity,int channel,const char *sound,int start,int length,int speed,int skip);
void AW_SpeechStop(int entity,int channel);
double AW_SpeechRemaining(void);
int AW_SpeechPose(int entity,int current,int frames,const char *model);
void AW_SpeechRelink(void);
void AW_SpeechShiftTiming(int elapsed,int start_time);
int AW_NavDecode(const byte *,int);
int AW_NavLoad(const char *);
int AW_NavStart(edict_t *,vec3_t);
int AW_NavStartDirect(edict_t *,vec3_t);   /* aw_nav.c: straight to the goal, no path grid (PIER-GUARD-WALKS-INTO-DOOR-65) */
/* aw_nav.c, PIER-GUARD-POST-STUCK-67: a walk through fixed measured points (no grid, no detour, no side steps), its
 * stop where the walker stands, its check counters (box inside a solid, waits for someone in the way) and their reset */
int AW_NavStartFixed(edict_t *,const vec3_t *,int);
void AW_NavStop(void);
long AW_NavFixedSolid(void);
long AW_NavFixedWaits(void);
long AW_NavFixedSettled(void);   /* fixed walks whose box started inside a solid and was lifted out at their start */
void AW_NavFixedReset(void);
int AW_ActorTurnToward(edict_t *,const vec3_t,float,double);   /* aw_nav.c: a slow turn toward a point (NPC-IDLE-TRACK-PLAYER-67) */
int AW_NavStep(double,int);
qboolean AW_ActorStep(edict_t *,vec3_t,double);
qboolean AW_ActorSettle(edict_t *);   /* aw_walk.c: one stuck search after a failed step, its clear spot kept */
/* Character animation kit (aw_anim.c, aw_anim.h). */
void AW_AnimInit(void);
void AW_AnimKitInit(void);
void AW_AnimKitTick(void);
/* DemoWind, the effects test kit (aw_demowind.c, docs/DEMOWIND.md). */
void AW_DemoWindInit(void);
void AW_DemoWindDraw(void);
int AW_DemoWindActive(void);
int AW_DemoWindKey(int key,int down);
/* The Halloween scene (aw_halloween.c, aw_halloween.h). */
void AW_HalloweenInit(void);
void AW_HalloweenTick(void);
void AW_HalloweenDraw(void);
int AW_HalloweenCamera(float origin[3],float angles[3]);
void AW_HalloweenServerReset(void);
/* Debug companion (aw_companion.c). */
void AW_CompanionInit(void);
void AW_CompanionPhysics(void);
void AW_CompanionSceneSpawn(edict_t *player);
int AW_CompanionEdict(edict_t *e);
int AW_CompanionHome(edict_t *e,vec3_t origin,vec3_t angles);
int AW_CompanionSkipSave(edict_t *e);
void AW_CompanionSaveSwap(int begin);
int AW_CompanionCrosshair(int x,int y);
int AW_CompanionButtons(int bits);
extern int (*aw_combat_buttons)(int bits);
int AW_CompanionPickMode(void);
int AW_CompanionPickAim(void);
void AW_CompanionKillMode(void);   /* dbg kill: the red-crosshair kill pick on or off (DBG-KILL-60) */
void AW_CompanionKillCrime(void);  /* dbg kill crime: the same pick, the kill counted as the player's (CRIME-59) */
/* DBG-SPAWN-MENU-67: dbg despawn, the same red-crosshair pick: the attack removes the aimed NPC or creature
 * (aw_companion_despawn), the right button, the second command or Escape leave; aw_companion_placeholder names the
 * model-only placeholders dbg spawn makes, which the pick also takes */
void AW_CompanionDespawnMode(void);
extern void (*aw_companion_despawn)(edict_t *e);
extern int (*aw_companion_placeholder)(edict_t *e);
/* dbg spawn [ID [model]] (aw_dbgspawn.c): no ID: the list box; ID: that record in front of the player, "model": only its
 * model, a placeholder. dbg despawn all (aw_mwhost.c): every actor dbg spawn made on this map goes. */
void AW_SpawnCommand(const char *id,const char *how);
void AW_MwscriptDespawnAll(void);
/* aw_mwhost.c: record ID in front of the player (FULL 1 with its stats, behaviour, items and script; 0 its model only); 1 made */
int AW_MwscriptSpawn(const char *id,int full);
/* Hooks set by AW_CompanionInit, defined beside their callers (NULL in
 * fixtures that compile those files alone): view.c, cl_input.c,
 * aw_scene.c, aw_save.c. */
extern int (*aw_companion_crosshair)(int x,int y);
extern int (*aw_companion_buttons)(int bits);
extern void (*aw_companion_scene)(edict_t *player);
extern int (*aw_companion_home)(edict_t *e,vec3_t origin,vec3_t angles);
/* Melee combat for every NPC (aw_combat.c, aw_combat.h) and the Vivec Arena
 * debug minigame (aw_arena.c). Hooks defined beside their callers: aw_ui.c,
 * aw_scene.c. */
void AW_CombatInit(void);
void AW_CombatPhysics(void);
int AW_CombatHurtPlayer(float damage,const char *cause);
/* Lava damage and the in-lava view tint (aw_lava.c, aw_lava.h, docs/LAVA.md). */
void AW_LavaInit(void);
void AW_LavaPhysics(void);
/* Breath and drowning under water (aw_breath.c, aw_breath.h, UNDERWATER-BREATH-62). */
void AW_BreathInit(void);
void AW_BreathPhysics(void);
int AW_LavaContentsShift(int eye_contents,int rgb[3],int *percent);
void AW_LavaEmbersDraw(void);
int AW_LavaPoolCount(void);
void AW_MusicCombat(int on);
/* TOMB-MUSIC-OVER-AMBIENT-60: a dungeon ambience loops on this map (aw_mwhost.c): the exploration group rests; the
 * battle group, the death and level-up tracks still play. Called every script tick; acts only on a change. */
void AW_MusicAmbience(int on);
void AW_MusicDeath(void);
int AW_MusicTriumph(void);   /* the level-up music once (aw_levelup.c) */
extern int (*aw_combat_enemy_bar)(float *fraction,float *alpha);
extern int (*aw_combat_guard_marker)(void);
extern void (*aw_combat_scene)(void);
int AW_ArenaActive(void);
void AW_ArenaEntities(void);
void AW_ArenaSpawn(edict_t *player);
int AW_ArenaKey(int key,int down);
void AW_ArenaDraw(void);
void AW_UIEnemyBar(float fraction,float alpha);
int AW_CompanionDistance(void);
int AW_CompanionMimic(void);
int AW_CompanionToggleWord(char *word);
int AW_MovieStart(void);
int AW_MovieScript(const char *file,int skip);   /* PlayBink: a catalogue video over the scene (MWSCRIPT-UNPLACED-ATTACH-62); SKIP 0: plays to its end (MWSCRIPT-PLAYBINK-SKIP-FLAG-68) */
void AW_MovieInit(void);
void AW_MovieStartup(void);
int AW_MovieActive(void);
int AW_MovieDebugActive(void);
int AW_MovieDebugPending(void);
void AW_MovieUpdate(void);
void AW_MovieDraw(void);
void AW_MoviePaint(portable_samplepair_t *,int,int);
byte *AW_MoviePalette(void);
int AW_MovieKey(int key,int down);
void AW_MovieCancel(void);   /* dbg completegamerestart skipintro: a movie that plays closed without its end's action */
void AW_IntroBegin(void);
/* dbg completegamerestart (aw_loadfail.c; OPENING-PLAYED-FROM-RESTART-75): why this disk has no ship opening (NULL: it
 * has one); New Game's path after the running game has ended, with or without the intro video */
const char *AW_IntroOpeningMissing(void);
void AW_IntroCompleteRestart(int skip_intro);
void AW_IntroInit(void);
void AW_IntroInputReport(void);
void AW_UIBookBegin(void);
int AW_UIFontSize(void);
int AW_UISetFontSize(int size);
void AW_UIBookEnd(void);
void AW_UISmallBegin(void);
void AW_UISmallEnd(void);
/* aw_reader.c: a note of the generic reader (reading/STEM.txt), 1 when open. AW_ReaderOpen shows its first line, a
 * speaker's name, above its text; AW_ReaderOpenRecord a note made from a book record of the game (the release papers),
 * its text only, as the original's scroll window (READER-TITLE-SHOWN-TWICE-76). */
int AW_ReaderOpen(const char *stem,int action);
int AW_ReaderOpenRecord(const char *stem,int action);
/* The player's text defines of an original line (%PCName, %PCRace, %PCClass), as in books. */
void AW_ExpandDialogue(char *out,int capacity,const char *source);
int AW_ReaderActive(void);
int AW_ReaderKey(int key);
void AW_ReaderDraw(void);
void AW_ReaderMouse(int dx,int dy);
/* CONTAINER-WINDOW-59: the container strip (aw_cstrip.c, aw_cstrip.h) reaches the input, the drawing and the scene's
 * prompt through these hooks (NULL until AW_CStripInit, as in the native tests that link those files alone). */
void AW_CStripInit(void);
extern int (*aw_cstrip_mouse)(int dx,int dy);      /* in_amiga.c */
extern int (*aw_cstrip_key)(int key);              /* aw_intro.c */
extern void (*aw_cstrip_draw)(void);               /* aw_intro.c */
extern int (*aw_cstrip_open_now)(void);            /* aw_scene.c */
int AW_ReaderResult(void);
void AW_BirthArt(int index,int x,int y);
int AW_IntroSpeak(int role,const char *stem);
edict_t *AW_IntroRole(int role);
int AW_OpeningTick(void);
void AW_OpeningDockStatus(void);   /* aw_opening.c: the dock guard's place and walk for aw_intro_status (PIER-GUARD-WALKS-INTO-DOOR-65) */
/* aw_opening.c, PIER-GUARD-POST-STUCK-67: the dock guard's fixed points from a place (the second walk or the first),
 * and the walk's switch from aw_intro_status's word (fixed / direct; 1 when it was one of them) */
int AW_OpeningPierRoute(const vec3_t from,int second,vec3_t points[6]);
int AW_OpeningDockRouteArg(const char *word);
int AW_OpeningLocked(void);
void AW_OpeningSpawn(void);
int AW_OpeningUse(void);
extern cvar_t aw_census_type;   /* OPENING-REGRESSION-64, aw_opening.c; registered in aw_debug.c */
int AW_CensusLegacy(void);   /* 1: the old hand-written captain box instead of his dialogue (census type legacy) */
int AW_CensusAmiwind(void);  /* 1: census type amiwind (the default): AmiWind's registration around the scripts */
int AW_CensusType(void);
extern int (*aw_opening_activate)(unsigned reference);   /* aw_mwhost.c: a reference's use as E (its OnActivate) */
extern int (*aw_opening_disable)(unsigned reference);    /* aw_mwhost.c: a script's Disable of the reference; 1 done */
unsigned long AW_OpeningShipRefsDisabled(void);          /* references the opening disabled that way (aw_intro_status) */
void AW_CensusTypeCommand(void);
void AW_CensusLegacyCommand(void);
int AW_OpeningTakeRefused(void);
int AW_SceneNpcAimed(void);   /* aw_scene.c: a person under the crosshair within reach */
extern int (*aw_census_take_refused)(void);   /* aw_inventory.c; set to AW_OpeningTakeRefused in aw_debug.c */
int AW_OpeningScriptMenu(int kind);  /* a script's race (1), class (2), birth (3), review (4) window; 1 opened */
int AW_IntroNamePrompt(void);        /* a script's name window (EnableNameMenu, v0.0.63); 1 opened */
int AW_IntroNamePromptOpen(void);    /* 1 while the name window is open */
extern int (*aw_intro_census_legacy)(void);   /* aw_intro.c's view of it (set in aw_debug.c; NULL: the new path) */
int AW_OpeningHint(const char **name,const char **action);
int AW_BarrierDecode(const byte *raw,int size);
int AW_BarrierLoad(void);
void AW_BarrierClip(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,edict_t *entity,trace_t *trace);
int AW_BarrierPointBlocked(const float *start,const float *end);   /* DROP-REFUSED-CENSUS-ROOM-67: a drop's point path */
void AW_IntroSpawn(void);
void AW_IntroTick(void);
void AW_IntroMove(usercmd_t *);
int AW_IntroButtons(int);
int AW_IntroImpulse(int);
int AW_IntroUse(void);
int AW_IntroKey(int);
void AW_IntroDraw(void);

void AW_WaitInit(void);
void AW_WaitTick(void);
int AW_DayGalleryClock(int actual_ms);
int AW_DayNightFrozen(void);
int AW_DayGalleryView(float *origin,float *angles);
void V_RenderCameraView(void);
int AW_WaitKey(int key);
int AW_WaitDraw(void);

void AW_UICenteredLines(int x,int y,int w,int h,const char *text);
void AW_UICenteredLinesUpTo(int x,int y,int w,int h,const char *text,int most);
/* UI-TEXT-BOX-CLEARANCE-64: the skin frame's edge and the clear rows every text box keeps between it and the ink */
#define AW_UI_FRAME_EDGE 4
#define AW_UI_TEXT_CLEAR 4
int AW_UICenteredLinesInk(int w,const char *text,int most);
int AW_UITextBoxNeeds(int ink);
int AW_UITextPanel(int x,int bottom,int w,int min_h,const char *text,int most);
int AW_UIHintBox(int x,int y,int w,int h,const char *text,int most);   /* a box without buttons, centred in the area */
const char *AW_UIPage(const char *text,int width,int rows,char *out,int capacity);

const char *AW_SceneWorldModel(const char *name);

/* On-demand map and earned journal. */
int AW_ViewEquipmentReady(void);
int AW_ViewInventoryEquipment(model_t *models[2],float origins[2][3],float angles[2][3]);
extern int (*aw_hand_block_item)(char id[64],char model[64]);
extern int (*aw_hand_weapon_item)(int *weapon,char model[64]);
int AW_ViewInventoryBody(model_t **model,int *frame);
int AW_ViewInventoryParts(model_t **models,int max,float scale[3]);   /* the assembled body's further parts, -1 none */
int AW_ViewInventoryHeld(model_t **model,int *frame);   /* the carried torch with the torch pose */
int AW_InventoryPreviewDraw(model_t *model,int frame,int x,int y,int width,int height,float angle);
void AW_InventoryPreviewClear(void);
int AW_ViewInventoryLive(void);   /* aw_view.c: the old live inventory preview selected */
void AW_ViewInventoryClear(void);
int AW_InventoryActive(void);
void AW_WorldUIInit(void);
int AW_WorldUIActive(void);
const char *AW_WorldUIName(void);     /* the open window for the remote state file (LOAD-STALL-SESSIONS-59) */
const char *AW_WaitWindowName(void);  /* aw_wait.c: "wait", "help", "rest" or "" */
void AW_WorldUICancelDrag(void);
int AW_WorldUIKey(int key,int down);
void AW_WorldUIMouse(int dx,int dy);
int AW_WorldUIDraw(void);

/* Placement-specific render pool; no new network or collision entities. */
void AW_RenderRangesNewMap(void);
qboolean AW_RenderRangeView(entity_t *entity,int pass,model_t *view);

/* THE "player dead" predicate (PLAYER-DEATH-LIMBO-35, docs/THIRD_PERSON.md "While dead"): the single-player
 * player's health is gone. Every focus name, hint, prompt, crosshair, voice line, greeting and activation path
 * asks it, and the input lock (aw_view.c AW_DeathLocked) is built on it: dead, nothing more is shown or done.
 * The original: OpenMW Player::activate refuses a dead player, Actors greet only a living one; the third-person
 * death camera shows no crosshair (camera.lua updateCrosshair). */
static inline int AW_PlayerDead(void)
{
    return sv.active && svs.maxclients==1 && svs.clients && svs.clients[0].edict &&
        svs.clients[0].edict->v.health<=0;
}

/* FRAME-WAIT-COUNTERS-59: every fopen, fread and fseek of the engine counts into the frame's disk wait
 * (aw_spike.h AW_DISK_BEGIN: nested calls count once). AmigaDOS calls made directly (Lock, Open, Read) are timed
 * where they matter (COM_FindFile). The wrappers (AW_DiskFopen, AW_DiskFread, AW_DiskFseek) and the fopen, fread
 * and fseek macros live in aw_spike.h (its AW_DISKWAIT_WRAPPED part), the frame timing header, so a timing edit
 * stays out of the CHIM world's stage keys (BUILD-ENGINE-SOURCE-KEY-BROAD-36). */
#if defined(AMIGA) && !defined(AW_DISKWAIT_NO_WRAP) && !defined(AW_DISKWAIT_WRAPPED)
#define AW_DISKWAIT_WRAPPED
#include "aw_spike.h"
#endif
