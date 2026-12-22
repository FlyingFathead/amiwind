/* SPDX-License-Identifier: GPL-2.0-or-later
 * The maps' names, titles and save IDs and the towns' rows, once for the whole engine (ENGINE-STATIC-BUFFER-AUDIT-75;
 * aw_maps.h says why): they are written in aw_maps.h and aw_town.h, and this unit alone compiles them when the engine's
 * Makefile sets AW_SHARED_TABLES. Without it, as in a native test, every unit has its own and this one is empty.
 */
#define AW_MAPS_OWNER
#include "aw_maps.h"
#include "aw_town.h"
#if AW_SHARED_TABLES
const aw_town_t aw_town_rows[AW_TOWN_COUNT]=AW_TOWN_ROWS;
#endif
