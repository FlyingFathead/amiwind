/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_LINKS_H
#define AW_LINKS_H
/* Prototypes of AmiWind engine functions that are called from another file
 * (or kept public for the host tests) and had no shared declaration: the
 * defining file and the callers include this header, so the compiler checks
 * every call and definition against one prototype (-Wmissing-prototypes,
 * ENGINE-STRICT-WARNINGS-36). Needs quakedef.h first. */

/* aw_arena.c */
void AW_ArenaCommand(int argc,char **argv);
void AW_ArenaInit(void);
void AW_ArenaEnd(void);
/* aw_cam.c */
int AW_CamSavesFolder(char *out,int size);
void AW_CamInit(void);
/* aw_companion.c */
int AW_ActorOutOfView(edict_t *e,edict_t *p);
int AW_StuckMethod(int kind);
/* aw_fog.c */
int AW_DrawDistance(void);
void AW_SetDrawDistance(int value);
/* the draw distance's one owner (REGIONAL-DRAW-DISTANCE-68): the Auto box, a map arrival, the per-view watch */
int AW_DrawDistanceAuto(void);
void AW_SetDrawDistanceAuto(int on);
void AW_DrawDistanceArrive(const float *origin);
void AW_DrawDistanceWatch(void);
void AW_FogDepths(byte *table,int distance);
void AW_FogDepthsScaled(byte *table,int distance,int scale);   /* the weather's fog depth (SOL-WEATHER-SKY-SNOW-68) */
int AW_FogExactActive(void);
float AW_FogExactDepth(void);
/* aw_gallery.c */
int AW_GalleryArenaEnter(const char *map);
void AW_GalleryArenaReload(void);
void AW_GalleryArenaLeave(void);
int AW_GalleryArenaBack(vec3_t origin,vec3_t angles);
void AW_GalleryHandsDrawn(edict_t *p);
int AW_GalleryFind(const char *search,int index,char *id,char *name,char *model,int *total);
/* aw_hud.c */
void Sbar_DeathmatchOverlay(void);
/* aw_menu.c */
void M_Menu_Main_f(void);
void M_Menu_Quit_f(void);
/* aw_opening.c */
int AW_OpeningStoryHidden(void);
/* aw_profile.c */
int AW_FpsTenths(void);
/* aw_scene.c */
int AW_SceneMapMarker(float *source);
/* the I-th door row of the loaded scene for the map's door markers (aw_scene.c): 1 door, 0 not this scene's, -1 end */
int AW_SceneMapDoor(int i,float *point,const char **name);
/* aw_scenery.c */
int AW_SceneryCount(void);
/* aw_walk.c */
int AW_TerrainFloor(edict_t *e,int player);
void AW_WalkPlayer(edict_t *p);
/* WATER-WALKING-NOT-ON-SURFACE-68: the player's Water Walking magnitude (aw_move.c sets it; NULL = none) and how often
 * the water's surface held him / could not (no open surface over him, no room to get there).
 * ACTOR-WATER-WALKING-NOT-APPLIED-75: the same hook answers for any actor's edict (an actor's step, AW_ActorStep) */
extern float (*aw_walk_water_walking)(edict_t *p);
void AW_WaterWalkCounts(unsigned long *lifts,unsigned long *refused);
/* ACTOR-WATER-WALKING-NOT-APPLIED-75 (slice 1b): a path search's cell on water: 1 when actor E with Water Walking would
 * stand on the water's surface at X Y with its origin within SPAN of Z, *FLOOR_Z its origin's height there (the
 * follow's and the fight's floods, aw_companion.c and aw_combat.c, declare it themselves) */
int AW_WalkWaterCell(edict_t *e,float x,float y,float z,float span,float *floor_z);
/* WATER-WALKING-DEEP-CAST-NOT-REFUSED-68: 1 when Water Walking may land on E now (dry feet, or under water no deeper
 * than fSwimHeightScale + 1 heights and with room up to the surface), 0 when the original refuses the cast */
int AW_WaterWalkCastable(edict_t *e);
/* STORM-WALK-NOT-SLOWED-68: the storm's factor on an actor's step MOVE (aw_move.c sets it; NULL = none) */
extern float (*aw_walk_storm_factor)(const float *move);

#endif
