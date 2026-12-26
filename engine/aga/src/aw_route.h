/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg route (aw_route.c; DBG-INTERACT-ROUTES-73 part 2): routes that worked, kept by name and walked again. The rules
 * and the file: aw_route_rules.h. */
#ifndef AW_ROUTE_H
#define AW_ROUTE_H
#include "aw_route_rules.h"
/* host.c, once a frame just before the command buffer runs: NULL (the default) unless a recording or a play runs */
extern void (*aw_route_frame)(void);
void AW_DbgRouteInit(void);
/* dbg writemap (DBG-WRITEMAP-ROUTE-77): 1 while the trail is on; aw_interact.c's say hands it each goto and interact
 * line while on; host.c Host_Shutdown writes its end */
extern int aw_trail_on;
void AW_TrailGoto(const char *text);
void AW_TrailQuit(void);
#endif
