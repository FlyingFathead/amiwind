/* SPDX-License-Identifier: GPL-2.0-or-later
 * Stable save IDs. Keep in sync with config/seyda_area.json and balmora_interiors.json; never reorder.
 */
#ifndef AW_MAPS_H
#define AW_MAPS_H
#include <string.h>
#include <stdio.h>
#include "aw_town_table.h"
#include "aw_layer_table.h"
#define AW_MAP_COUNT 60
#define AW_INTERIOR_MAP_BASE (AW_MAP_COUNT+8192)
#define AW_INTERIOR_MAP_COUNT 2
#define AW_INTERIOR_MAP_END (AW_INTERIOR_MAP_BASE+AW_INTERIOR_MAP_COUNT)
/* Towns after Seyda and Balmora (aw_town_table.h rows AW_TOWN_FIXED_COUNT..)
 * take fixed IDs here, clear of the appendable interior range. */
#define AW_TOWN_MAP_BASE 16384
/* Interiors of the table's towns (aw_town_table.h, append-only lists) take
 * fixed IDs after the extra towns' range. */
#define AW_TOWN_INTERIOR_BASE (AW_TOWN_MAP_BASE+4096)
/* Batch rooms (config/room-batches.json, tools/room_batches.py) take fixed IDs by their id after the
 * town interiors' range; an id a town or scene list holds is "" (that room keeps its own name and ID). */
#define AW_ROOM_BATCH_BASE (AW_TOWN_INTERIOR_BASE+4096)
#define AW_SCENE_COUNT (AW_ROOM_BATCH_BASE+AW_ROOM_BATCH_COUNT)
/* The expansions' rooms (aw_layer_table.h, config/room-batches-tribunal.json and -bloodmoon.json) take fixed IDs by
 * their id from their own base, 4096 each, after the base batch rooms' range: an expansion never moves a base ID.
 * The engine always carries all three lists (one engine for every combination of expansions); an ID in an
 * expansion's range that this engine's table does not name is titled "needs <expansion>" (AW_MapLayer). */
#define AW_TRIBUNAL_ROOM_BASE (AW_ROOM_BATCH_BASE+4096)
#define AW_BLOODMOON_ROOM_BASE (AW_TRIBUNAL_ROOM_BASE+4096)
#define AW_LAYER_ROOM_END (AW_BLOODMOON_ROOM_BASE+4096)
typedef char aw_town_extra_range_check[AW_TOWN_EXTRA_COUNT<4096?1:-1];
typedef char aw_town_interior_range_check[AW_TOWN_INTERIOR_COUNT<4096?1:-1];
typedef char aw_room_batch_range_check[AW_ROOM_BATCH_COUNT<4096?1:-1];
typedef char aw_tribunal_room_range_check[AW_TRIBUNAL_ROOM_COUNT<=4096?1:-1];
typedef char aw_bloodmoon_room_range_check[AW_BLOODMOON_ROOM_COUNT<=4096?1:-1];
/* ENGINE-STATIC-BUFFER-AUDIT-75: the functions from here to AW_BloodmoonRoomTitle and from AW_MapId to the end hold the
 * tables of the maps' names and titles. As functions of this header each of the engine's eleven units that asks for one
 * name carried its own copy of the tables and of every name in them, and the Amiga linker merges neither: 232,464 bytes
 * of the program, all of it in memory while the game runs. The engine's Makefile sets AW_SHARED_TABLES: there every
 * unit sees the declarations below and aw_maps.c alone (AW_MAPS_OWNER) holds the functions and their tables. Without
 * it (the native tests and tools, which compile one or two units) they stay functions of this header. AW_MapName's
 * text of an open-world map stands until the next call from any unit: read it or copy it at once.
 * tools/repeated_tables.py refuses an engine build in which a table is compiled into more than one unit again. */
#ifndef AW_SHARED_TABLES
#define AW_SHARED_TABLES 0
#endif
#if AW_SHARED_TABLES
const char *AW_InteriorMapName(int n);
const char *AW_TownExtraName(int n);
const char *AW_TownExtraTitle(int n);
const char *AW_TownInteriorName(int n);
const char *AW_TownInteriorTitle(int n);
int AW_TownInteriorTown(int n);
const char *AW_RoomBatchName(int n);
const char *AW_RoomBatchTitle(int n);
const char *AW_TribunalRoomName(int n);
const char *AW_TribunalRoomTitle(int n);
const char *AW_BloodmoonRoomName(int n);
const char *AW_BloodmoonRoomTitle(int n);
int AW_MapId(const char *name);
const char *AW_MapName(int id);
const char *AW_MapTitle(int id);
int AW_MapLogicalId(const char *name);
int AW_MapInteriorSection(const char *name);
#define AW_MAPS_FN
#else
#define AW_MAPS_FN static __inline__
#endif
#if !AW_SHARED_TABLES || defined(AW_MAPS_OWNER)   /* the tables' functions, first part */
AW_MAPS_FN const char *AW_InteriorMapName(int n)
{
    static const char *const names[AW_INTERIOR_MAP_COUNT]={"mi5b8154939f7aa","mi5b8154939f7ab"};
    return n>=0 && n<AW_INTERIOR_MAP_COUNT?names[n]:"";
}

AW_MAPS_FN const char *AW_TownExtraName(int n)
{
    static const char *const names[AW_TOWN_EXTRA_COUNT>0?AW_TOWN_EXTRA_COUNT:1]=AW_TOWN_EXTRA_NAMES;
    return n>=0 && n<AW_TOWN_EXTRA_COUNT?names[n]:"";
}
AW_MAPS_FN const char *AW_TownExtraTitle(int n)
{
    static const char *const titles[AW_TOWN_EXTRA_COUNT>0?AW_TOWN_EXTRA_COUNT:1]=AW_TOWN_EXTRA_TITLES;
    return n>=0 && n<AW_TOWN_EXTRA_COUNT?titles[n]:"Cancel";
}

AW_MAPS_FN const char *AW_TownInteriorName(int n)
{
    static const char *const names[AW_TOWN_INTERIOR_COUNT>0?AW_TOWN_INTERIOR_COUNT:1]=AW_TOWN_INTERIOR_NAMES;
    return n>=0 && n<AW_TOWN_INTERIOR_COUNT?names[n]:"";
}
AW_MAPS_FN const char *AW_TownInteriorTitle(int n)
{
    static const char *const titles[AW_TOWN_INTERIOR_COUNT>0?AW_TOWN_INTERIOR_COUNT:1]=AW_TOWN_INTERIOR_TITLES;
    return n>=0 && n<AW_TOWN_INTERIOR_COUNT?titles[n]:"Cancel";
}
/* Table row of the town whose door bank leads into a town interior, or -1. */
AW_MAPS_FN int AW_TownInteriorTown(int n)
{
    static const int towns[AW_TOWN_INTERIOR_COUNT>0?AW_TOWN_INTERIOR_COUNT:1]=AW_TOWN_INTERIOR_TOWNS;
    return n>=0 && n<AW_TOWN_INTERIOR_COUNT?towns[n]:-1;
}

AW_MAPS_FN const char *AW_RoomBatchName(int n)
{
    static const char *const names[AW_ROOM_BATCH_COUNT>0?AW_ROOM_BATCH_COUNT:1]=AW_ROOM_BATCH_NAMES;
    return n>=0 && n<AW_ROOM_BATCH_COUNT?names[n]:"";
}
AW_MAPS_FN const char *AW_RoomBatchTitle(int n)
{
    static const char *const titles[AW_ROOM_BATCH_COUNT>0?AW_ROOM_BATCH_COUNT:1]=AW_ROOM_BATCH_TITLES;
    return n>=0 && n<AW_ROOM_BATCH_COUNT && titles[n][0]?titles[n]:"Cancel";
}

AW_MAPS_FN const char *AW_TribunalRoomName(int n)
{
    static const char *const names[AW_TRIBUNAL_ROOM_COUNT>0?AW_TRIBUNAL_ROOM_COUNT:1]=AW_TRIBUNAL_ROOM_NAMES;
    return n>=0 && n<AW_TRIBUNAL_ROOM_COUNT?names[n]:"";
}
AW_MAPS_FN const char *AW_TribunalRoomTitle(int n)
{
    static const char *const titles[AW_TRIBUNAL_ROOM_COUNT>0?AW_TRIBUNAL_ROOM_COUNT:1]=AW_TRIBUNAL_ROOM_TITLES;
    return n>=0 && n<AW_TRIBUNAL_ROOM_COUNT?titles[n]:"";
}
AW_MAPS_FN const char *AW_BloodmoonRoomName(int n)
{
    static const char *const names[AW_BLOODMOON_ROOM_COUNT>0?AW_BLOODMOON_ROOM_COUNT:1]=AW_BLOODMOON_ROOM_NAMES;
    return n>=0 && n<AW_BLOODMOON_ROOM_COUNT?names[n]:"";
}
AW_MAPS_FN const char *AW_BloodmoonRoomTitle(int n)
{
    static const char *const titles[AW_BLOODMOON_ROOM_COUNT>0?AW_BLOODMOON_ROOM_COUNT:1]=AW_BLOODMOON_ROOM_TITLES;
    return n>=0 && n<AW_BLOODMOON_ROOM_COUNT?titles[n]:"";
}
#endif
/* The expansion an ID's range belongs to ("Tribunal", "Bloodmoon"), or NULL for a base ID. */
static __inline__ const char *AW_MapLayer(int id)
{
    if(id>=AW_TRIBUNAL_ROOM_BASE && id<AW_BLOODMOON_ROOM_BASE)return "Tribunal";
    if(id>=AW_BLOODMOON_ROOM_BASE && id<AW_LAYER_ROOM_END)return "Bloodmoon";
    return NULL;
}

/* Open-world maps: Vvardenfell's region maps "vfNNNN" take terrain IDs 0..4095, Solstheim's frame maps "slNNNN"
 * (the Bloodmoon layer, world/regions-sl.awr) 4096..8191, so a save ID of either island never moves
 * (WORLD-REGION-NAMES-VF-ONLY-64). */
#define AW_SOLSTHEIM_TERRAIN_BASE 4096
/* Mournhold's district frame maps "mhNNNN" (the Tribunal layer's own small map, world/regions-mh.awr) take the last
 * 256 IDs of that block, 7936..8191: no ID after the block moves, and Solstheim keeps 3840 (it has 144 land cells). */
#define AW_MOURNHOLD_TERRAIN_BASE 7936
#define AW_TERRAIN_END 8192
static __inline__ int AW_TerrainId(const char *name)
{
    int i,n=0,sl,mh;if(strlen(name)!=6)return -1;
    sl=name[0]=='s' && name[1]=='l';mh=name[0]=='m' && name[1]=='h';
    if(!sl && !mh && (name[0]!='v' || name[1]!='f'))return -1;
    for(i=2;i<6;i++){if(name[i]<'0' || name[i]>'9')return -1;n=n*10+name[i]-'0';}
    if(mh)return n<AW_TERRAIN_END-AW_MOURNHOLD_TERRAIN_BASE?AW_MOURNHOLD_TERRAIN_BASE+n:-1;
    if(sl)return n<AW_MOURNHOLD_TERRAIN_BASE-AW_SOLSTHEIM_TERRAIN_BASE?AW_SOLSTHEIM_TERRAIN_BASE+n:-1;
    return n<AW_SOLSTHEIM_TERRAIN_BASE?n:-1;
}
/* The open-world map name of terrain ID T ("vfNNNN", "slNNNN" or "mhNNNN") into OUT (at least 7 bytes). */
static __inline__ void AW_TerrainName(int t,char *out)
{
    if(t>=AW_MOURNHOLD_TERRAIN_BASE)sprintf(out,"mh%04ld",(long)(t-AW_MOURNHOLD_TERRAIN_BASE));
    else if(t>=AW_SOLSTHEIM_TERRAIN_BASE)sprintf(out,"sl%04ld",(long)(t-AW_SOLSTHEIM_TERRAIN_BASE));
    else sprintf(out,"vf%04ld",(long)t);
}
/* The land of terrain ID T: "Mournhold", "Solstheim" or "Vvardenfell". */
static __inline__ const char *AW_TerrainLand(int t)
{
    return t>=AW_MOURNHOLD_TERRAIN_BASE?"Mournhold":t>=AW_SOLSTHEIM_TERRAIN_BASE?"Solstheim":"Vvardenfell";
}
/* A region name without its land's name in front ("Solstheim, Brodir Grove Region" on Solstheim reads "Brodir
 * Grove Region": the HUD names the land first, then the region in it). Any land, any region; NULL stays NULL. */
static __inline__ const char *AW_RegionInLand(const char *land,const char *region)
{
    size_t n;
    if(!land || !region)return region;
    n=strlen(land);
    return n && !strncmp(region,land,n) && region[n]==',' && region[n+1]==' ' && region[n+2]?region+n+2:region;
}
/* The land an open-world map lies on: "Solstheim" or "Mournhold" for their frame maps, else "Vvardenfell". */
static __inline__ const char *AW_IslandOf(const char *map)
{
    return AW_TerrainLand(map?AW_TerrainId(map):-1);
}
#if !AW_SHARED_TABLES || defined(AW_MAPS_OWNER)   /* the tables' functions, second part (declared above) */
AW_MAPS_FN int AW_MapId(const char *name)
{
    static const char *const names[AW_MAP_COUNT] = {"prison","seyda","census","tradehouse","warehouse","draren","eldafire","erene","fargoth","finemouth","foryn","indrele","lighthouse","terurise","vodunius","addamasartus","balmora","bmastius","bmbalyn","bmcaius","bmclagius","bmcouncil","bmbooks","bmdralasa","bmdralcea","bmdralosa","bmdrarayne","bmstorage","bmdura","bmeastguard","bmeightplates","bmeddie","bmfighters","bmmages","bmhecerinde","bmhlaalo","bmhlaalucouncil","bmitan","bmkarlirah","bmluckylockup","bmmeldor","bmmilie","bmmoragtong","bmnalcarya","bmnerano","bmninetoes","bmravirr","bmrarayn","bmrithleen","bmsouthwall","bmtemple","bmrazorhole","bmtsiya","bmtyermaillin","bmtyravel","bmvorar","bmvori","bmwestnorth","bmwestsouth","tharystomb"};
    int i;
    for(i=0;i<AW_MAP_COUNT;i++)if(!strcmp(name,names[i]))return i;
    i=AW_TerrainId(name);if(i>=0)return AW_MAP_COUNT+i;
    for(i=0;i<AW_INTERIOR_MAP_COUNT;i++)if(!strcmp(name,AW_InteriorMapName(i)))return AW_INTERIOR_MAP_BASE+i;
    for(i=0;i<AW_TOWN_EXTRA_COUNT;i++)if(!strcmp(name,AW_TownExtraName(i)))return AW_TOWN_MAP_BASE+i;
    for(i=0;i<AW_TOWN_INTERIOR_COUNT;i++)if(!strcmp(name,AW_TownInteriorName(i)))return AW_TOWN_INTERIOR_BASE+i;
    /* batch rooms: "ri" and 10 hex digits (room_batches.room_map); only such a name is looked up */
    if(name[0]=='r' && name[1]=='i' && strlen(name)==12)
    {
        for(i=0;i<AW_ROOM_BATCH_COUNT;i++)if(!strcmp(name,AW_RoomBatchName(i)))return AW_ROOM_BATCH_BASE+i;
        for(i=0;i<AW_TRIBUNAL_ROOM_COUNT;i++)if(AW_TribunalRoomName(i)[0] && !strcmp(name,AW_TribunalRoomName(i)))return AW_TRIBUNAL_ROOM_BASE+i;
        for(i=0;i<AW_BLOODMOON_ROOM_COUNT;i++)if(AW_BloodmoonRoomName(i)[0] && !strcmp(name,AW_BloodmoonRoomName(i)))return AW_BLOODMOON_ROOM_BASE+i;
    }
    return -1;
}
AW_MAPS_FN const char *AW_MapName(int id)
{
    static const char *const names[AW_MAP_COUNT] = {"prison","seyda","census","tradehouse","warehouse","draren","eldafire","erene","fargoth","finemouth","foryn","indrele","lighthouse","terurise","vodunius","addamasartus","balmora","bmastius","bmbalyn","bmcaius","bmclagius","bmcouncil","bmbooks","bmdralasa","bmdralcea","bmdralosa","bmdrarayne","bmstorage","bmdura","bmeastguard","bmeightplates","bmeddie","bmfighters","bmmages","bmhecerinde","bmhlaalo","bmhlaalucouncil","bmitan","bmkarlirah","bmluckylockup","bmmeldor","bmmilie","bmmoragtong","bmnalcarya","bmnerano","bmninetoes","bmravirr","bmrarayn","bmrithleen","bmsouthwall","bmtemple","bmrazorhole","bmtsiya","bmtyermaillin","bmtyravel","bmvorar","bmvori","bmwestnorth","bmwestsouth","tharystomb"};
    static char terrain[8];
    if(id>=AW_MAP_COUNT && id<AW_INTERIOR_MAP_BASE){AW_TerrainName(id-AW_MAP_COUNT,terrain);return terrain;}
    if(id>=AW_INTERIOR_MAP_BASE && id<AW_INTERIOR_MAP_END)return AW_InteriorMapName(id-AW_INTERIOR_MAP_BASE);
    if(id>=AW_TOWN_MAP_BASE && id<AW_TOWN_INTERIOR_BASE)return AW_TownExtraName(id-AW_TOWN_MAP_BASE);
    if(id>=AW_TOWN_INTERIOR_BASE && id<AW_TOWN_INTERIOR_BASE+AW_TOWN_INTERIOR_COUNT)return AW_TownInteriorName(id-AW_TOWN_INTERIOR_BASE);
    if(id>=AW_ROOM_BATCH_BASE && id<AW_SCENE_COUNT)return AW_RoomBatchName(id-AW_ROOM_BATCH_BASE);
    if(id>=AW_TRIBUNAL_ROOM_BASE && id<AW_BLOODMOON_ROOM_BASE)return AW_TribunalRoomName(id-AW_TRIBUNAL_ROOM_BASE);
    if(id>=AW_BLOODMOON_ROOM_BASE && id<AW_LAYER_ROOM_END)return AW_BloodmoonRoomName(id-AW_BLOODMOON_ROOM_BASE);
    return id>=0 && id<AW_MAP_COUNT ? names[id] : "";
}
AW_MAPS_FN const char *AW_MapTitle(int id)
{
    static const char *const titles[AW_MAP_COUNT] = {"Imperial Prison Ship","Seyda Neen","Census and Excise Office","Arrille's Tradehouse","Census and Excise Warehouse","Draren Thiralas' House","Eldafire's House","Erene Llenim's Shack","Fargoth's House","Fine-Mouth's Shack","Foryn Gilnith's Shack","Indrele Rathryon's Shack","Lighthouse","Terurise Girvayne's House","Vodunius Nuccius' House","Addamasartus","Balmora","Astius Hanotepelus' House","Balyn Omarel's House","Caius Cosades' House","Clagius Clanler: Outfitter","Council Club","Dorisa Darvel: Bookseller","Dralasa Nithryon: Pawnbroker","Dralcea Arethi's House","Dralosa Athren's House","Drarayne Thelas' House","Drarayne Thelas' Storage","Dura gra-Bol's House","Eastern Guard Tower","Eight Plates","Fast Eddie's House","Guild of Fighters","Guild of Mages","Hecerinde's House","Hlaalo Manor","Hlaalu Council Manor","Itan's House","Karlirah's House","Lucky Lockup","Meldor: Armorer","Milie Hastien: Fine Clothier","Morag Tong Guild","Nalcarya of White Haven: Fine Alchemist","Nerano Manor","Nine Toes' House","Ra'Virr: Trader","Rarayn Radarys' House","Rithleen's House","South Wall Cornerclub","Temple","The Razor Hole","Tsiya's House","Tyermaillin's House","Tyravel Manor","Vorar Helas' House","Vori's House","Western Guard Tower North","Western Guard Tower South","Tharys Ancestral Tomb"};
    if(id>=AW_MAP_COUNT && id<AW_INTERIOR_MAP_BASE)
        return AW_TerrainLand(id-AW_MAP_COUNT);
    if(id>=AW_INTERIOR_MAP_BASE && id<AW_INTERIOR_MAP_END)return "Abaelun Mine";
    if(id>=AW_TOWN_MAP_BASE && id<AW_TOWN_INTERIOR_BASE)return AW_TownExtraTitle(id-AW_TOWN_MAP_BASE);
    if(id>=AW_TOWN_INTERIOR_BASE && id<AW_TOWN_INTERIOR_BASE+AW_TOWN_INTERIOR_COUNT)return AW_TownInteriorTitle(id-AW_TOWN_INTERIOR_BASE);
    if(id>=AW_ROOM_BATCH_BASE && id<AW_SCENE_COUNT)return AW_RoomBatchTitle(id-AW_ROOM_BATCH_BASE);
    if(AW_MapLayer(id)){
        const char *title=id<AW_BLOODMOON_ROOM_BASE?AW_TribunalRoomTitle(id-AW_TRIBUNAL_ROOM_BASE)
                                                   :AW_BloodmoonRoomTitle(id-AW_BLOODMOON_ROOM_BASE);
        return title[0]?title:id<AW_BLOODMOON_ROOM_BASE?"needs Tribunal":"needs Bloodmoon";
    }
    return id>=0 && id<AW_MAP_COUNT ? titles[id] : "Cancel";
}
/* Actor facts use the original cell; save.scene still names the physical section. */
AW_MAPS_FN int AW_MapLogicalId(const char *name)
{
    int id=AW_MapId(name);
    return id>=AW_INTERIOR_MAP_BASE && id<AW_INTERIOR_MAP_END?AW_INTERIOR_MAP_BASE:id;
}
/* Physical sections of one sectioned interior (aw_section.c). */
AW_MAPS_FN int AW_MapInteriorSection(const char *name)
{
    int id=AW_MapId(name);
    return id>=AW_INTERIOR_MAP_BASE && id<AW_INTERIOR_MAP_END;
}
#endif   /* the tables' functions, second part */
#endif
