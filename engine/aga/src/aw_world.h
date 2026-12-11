/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_WORLD_H
#define AW_WORLD_H
int AW_WorldDestination(const char *,const float *,char *,float *);
/* The shared conversion (CHIM-FRAME-SOURCE-CONVERSION-59): the region table first, then the loaded CHIM frame. */
int AW_WorldToSource(const char *,const float *,float *);
int AW_SourceToWorld(const char *,const float *,float *);
/* The region table alone, the shared conversion's first half; no other file calls these. */
int AW_RegionWorldToSource(const char *,const float *,float *);
int AW_RegionSourceToWorld(const char *,const float *,float *);
int AW_WorldMapTarget(const float *,char *,float *);
/* DEBUG-TP-MINIWIND-36: a disk without the open-world table (a MiniWind) and a point inside the loaded map */
int AW_WorldHasDirectory(void);
int AW_WorldLoadedTarget(const char *,const float *,char *,float *);
int AW_CellMap(int,int,char *,int);
int AW_TownFrame(const char *,float *,float *);
const char *AW_SceneName(void);
const char *AW_SceneWalkModel(void);
int AW_MapTeleport(const float *);
int AW_MapTeleportAt(const float *,int);
int AW_SceneLoadRoom(const char *,const float *,float);
int AW_SceneShot(int,const char *,const float *,int,float,float);
/* dbg recall (DBG-MARK-RECALL-73): GLOBAL outdoors (dbg tp X Y Z's route) or MAP at POINT (a door's load), YAW, PITCH,
 * the load's name; 1 loading, 0 unavailable. And the hold of a debug teleport typed during a load (1 held). */
int AW_SceneDebugRecall(const float *global,const char *map,const float *point,float yaw,float pitch,const char *how);
int AW_SceneTpHold(const char *command);
/* The game's Recall (MARK-RECALL-73, aw_spellmark.c): the same routes, the load a script's (no followers). */
int AW_SceneSpellRecall(const float *global,const char *map,const float *point,float yaw,float pitch);
qboolean AW_MapPlaceBelow(edict_t *,const float *);
qboolean AW_MapPlace(edict_t *,const float *);
int AW_WorldContains(const char *,const float *);
int AW_WorldRegionCentres(float *,int);
const char *AW_RegionNameAt(const float *source_coordinates);int AW_RegionIndexAt(const float *source_coordinates);
/* the original's name of the exterior cell there: its own name, else its region's (MAP-VERSION-2-DEFAULT-68) */
const char *AW_CellNameAt(const float *source_coordinates);
/* CHIM-CROSSING-SLUGGISH-43: the resident region names forgotten; the next lookup reads the catalogue again */
void AW_RegionNamesFlush(void);
#endif
