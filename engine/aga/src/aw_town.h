/* SPDX-License-Identifier: GPL-2.0-or-later
 * Data-driven town table. Rows come from aw_town_table.h, generated from
 * config/towns.json and the town configs (tools/town_table.py), like the
 * other converted id1/world tables: no town name is compiled into the
 * region, world, fog, scenery or scene code. Header-only so every native
 * test that compiles one of those modules gets the same table.
 */
#ifndef AW_TOWN_H
#define AW_TOWN_H
#include <string.h>
/* Intro docks and Census courtyard sub-scenes (Seyda Neen). */
#define AW_TOWN_SEYDA_SCENES 1
/* Without its region directory the town runs as one full legacy map
 * (LEGACY TOWN REGIONS below). */
#define AW_TOWN_LEGACY_PAYLOAD 2
/* LEGACY TOWN REGIONS (retired behind this flag, BUILD-LEGACY-ENGINE-PATHS-48):
 * a town streamed as region maps (aw_region.c: AW_RegionCrossing,
 * AW_RegionAhead, the region branches of AW_RegionSelect, AW_RegionWorldModel
 * and AW_TownArrival) or run as one full map (AW_TOWN_LEGACY_PAYLOAD). Every
 * shipped town runs on its CHIM frame map; these paths run only in an image
 * made with --builder legacy (no CHIM world) or after "chim_towns 0" (the A/B
 * of a historical regression). 1 (default) keeps them, as those builds still
 * reach them (no method is deleted); 0 builds the engine without them: every
 * CHIM town runs the same (tests/aga_region_chim_only_test.c). */
#ifndef AW_LEGACY_TOWN_REGIONS
#define AW_LEGACY_TOWN_REGIONS 1
#endif
/* Own door bank only; never the shared scene-doors.txt/scene-links.txt. */
#define AW_TOWN_OWN_DOORS 4
/* func_wall placements go to the shared scenery catalogue (aw_scenery.c). */
#define AW_TOWN_SCENERY 8
/* The scenery catalogue of one map (aw_scenery.c); the builder gates every
 * region map on it (tools/map_engine_limits.py). */
#define AW_SCENERY_MAX_PLACEMENTS 1000
/* dbg tp <town> uses the region directory's arrival point. */
#define AW_TOWN_TELEPORT 16
/* Arrival and respawn use interior-style ground placement. */
#define AW_TOWN_GROUND_PLACE 32
#include "aw_town_table.h"
typedef struct {
    const char *name,*title,*prefix,*regions,*travel_npc,*travel_target;
    int region_cap,draw_distance,world_slot,flags,travel_return,handoff;
    float origin[3],core[4];
} aw_town_t;
/* ENGINE-STATIC-BUFFER-AUDIT-75: in the engine (AW_SHARED_TABLES, its Makefile) the rows are in aw_maps.c, once; as a
 * table of this header each of the eight units that ask for a town held them and their texts. A native test, which
 * compiles one or two units, has them here. */
#ifndef AW_SHARED_TABLES
#define AW_SHARED_TABLES 0
#endif
#if AW_SHARED_TABLES
extern const aw_town_t aw_town_rows[AW_TOWN_COUNT];
#endif
static __inline__ const aw_town_t *AW_Town(int i)
{
#if !AW_SHARED_TABLES
    static const aw_town_t aw_town_rows[AW_TOWN_COUNT]=AW_TOWN_ROWS;
#endif
    return i>=0 && i<AW_TOWN_COUNT?&aw_town_rows[i]:NULL;
}
/* Index of the town whose runtime map (sv.name) is name, or -1. */
static __inline__ int AW_TownFind(const char *name)
{
    int i;if(!name)return -1;
    for(i=0;i<AW_TOWN_COUNT;i++)if(!strcmp(name,AW_Town(i)->name))return i;
    return -1;
}
/* Index of the town owning a region map name (prefix + 3 digits below its
 * region cap, e.g. bm000..bm063), or -1. */
static __inline__ int AW_TownRegionMap(const char *name)
{
    int i,k,n;const aw_town_t *t;
    if(!name || strlen(name)!=5)return -1;
    for(i=0;i<AW_TOWN_COUNT;i++){
        t=AW_Town(i);if(strncmp(name,t->prefix,2))continue;
        for(n=0,k=2;k<5;k++){if(name[k]<'0' || name[k]>'9')return -1;n=n*10+name[k]-'0';}
        return n<t->region_cap?i:-1;
    }
    return -1;
}
static __inline__ int AW_TownFlag(const char *name,int flag)
{
    int i=AW_TownFind(name);
    return i>=0 && (AW_Town(i)->flags&flag)!=0;
}
#endif
