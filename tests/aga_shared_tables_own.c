/* SPDX-License-Identifier: GPL-2.0-or-later
 * ENGINE-STATIC-BUFFER-AUDIT-75: the maps' tables and the towns' rows as this unit's own copies, the way every unit had
 * them before the engine kept them once (aw_maps.h, aw_town.h without AW_SHARED_TABLES), for
 * tests/aga_shared_tables_test.c to compare with. */
#undef AW_SHARED_TABLES
#define AW_SHARED_TABLES 0
#include "aw_maps.h"
#include "aw_town.h"
#include "aga_shared_tables_test.h"
const tables_t own_tables={TABLES};
