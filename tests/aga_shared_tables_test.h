/* SPDX-License-Identifier: GPL-2.0-or-later
 * The functions tests/aga_shared_tables_test.c compares, as each of its two units sees them. */
typedef struct {
    const char *(*by_number[13])(int n);
    int (*number_of)(int n);
    int (*of_name[3])(const char *name);
    const aw_town_t *(*town)(int i);
    int (*town_of[2])(const char *name);
} tables_t;
#define TABLES \
    {AW_InteriorMapName,AW_TownExtraName,AW_TownExtraTitle,AW_TownInteriorName,AW_TownInteriorTitle,AW_RoomBatchName,\
     AW_RoomBatchTitle,AW_TribunalRoomName,AW_TribunalRoomTitle,AW_BloodmoonRoomName,AW_BloodmoonRoomTitle,AW_MapTitle,\
     AW_MapName},\
    AW_TownInteriorTown,{AW_MapId,AW_MapLogicalId,AW_MapInteriorSection},AW_Town,{AW_TownFind,AW_TownRegionMap}
extern const tables_t own_tables;
