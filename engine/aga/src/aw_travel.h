/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_TRAVEL_H
#define AW_TRAVEL_H
/* The travel services (TRAVEL-SERVICES-CHIM-51): id1/travel.txt (tools/prepare_travel.py) holds every caravaner,
 * shipmaster, gondolier and guild guide of the game data with its destinations on this image's maps. The rules
 * (aw_travel_rules.c) are host-tested by tests/aga_travel_test.c; aw_scene.c opens the menu and makes the ride. */
#define AW_TRAVEL_ROWS 4          /* tools/prepare_travel.py ROWS_PER_PROVIDER: the most any provider of the three
                                     masters offers, and what the menu box holds with Cancel */
#define AW_TRAVEL_LABEL 48        /* tools/prepare_travel.py LABEL_BYTES + 1 */
#define AW_TRAVEL_MAP 16
typedef struct {
    char map[AW_TRAVEL_MAP];      /* the map to load (a town or region frame, a room) */
    float arrival[3],yaw;         /* where the player stands there, in that map's units */
    float source[3];              /* the destination in the original coordinates (the price and hours) */
    int price,hours;              /* the build's price and hours from the provider's own placement */
    char label[AW_TRAVEL_LABEL];  /* the destination's cell name (or region name outdoors) */
} aw_travel_row_t;
typedef struct {
    float mult,time_mult;         /* fTravelMult, fTravelTimeMult */
    int guild_price;              /* fMagesGuildTravel */
    int interior;                 /* the provider stands in an interior: the guild price, no time passes */
    int count;
    aw_travel_row_t rows[AW_TRAVEL_ROWS];
} aw_travel_t;
/* The rows of PROVIDER (an actor record id, compared without case) in TEXT, the whole table file. Returns the row
 * count (0: the provider offers no destination this image holds), -1 when TEXT is not a travel table. */
int AW_TravelParse(const char *text,const char *provider,aw_travel_t *out);
/* The price and hours of ROW: from PLAYER (the player's original coordinates; NULL when unknown) as OpenMW reckons
 * them, else the table's own. */
void AW_TravelCost(const aw_travel_t *t,int row,const float *player,int *price,int *hours);
/* The unbuilt-target guard (a layer, an expansion's cell, not in this image): the rows whose map BUILT(map, ctx)
 * refuses are left out of the menu, kept order, as OpenMW's travel window leaves out a destination of an unknown cell
 * (apps/openmw/mwgui/travelwindow.cpp: logged, not offered). SKIPPED (may be NULL) gets the first such map. Returns
 * how many rows were left out. */
int AW_TravelKeepBuilt(aw_travel_t *t,int (*built)(const char *map,void *ctx),void *ctx,char *skipped,int size);
/* DBG-TRAVEL-SERVICE-75 (dbg travel ride ROW, aw_scene.c): the destination row WORDS names among the COUNT LABELS of the
 * open menu (Cancel not counted): its number from 1, or its label compared by letters and digits alone, without case
 * (the console's word splitting cuts a label at its spaces, quotes and colons). Returns the row's index, or -1 with
 * the reason in WHY (no such row; Cancel, which is not a destination). */
int AW_TravelPick(const char *words,const char *const *labels,int count,char *why,int size);
/* the dialogue window's Travel (aw_scene.c): this speaker offers travel; the menu opened once the window has closed */
struct edict_s;
int AW_SceneTravelOffers(struct edict_s *e);
void AW_SceneTravelWith(struct edict_s *e);
#endif
