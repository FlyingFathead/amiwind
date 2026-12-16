/* SPDX-License-Identifier: GPL-2.0-or-later
 * Divine and Almsivi Intervention (DIVINE-ALMSIVI-INTERVENTION-74; docs/MAGIC_EFFECTS.md "Divine and Almsivi
 * Intervention"). Rules from OpenMW 0.53 (read, not copied):
 *  - apps/openmw/mwmechanics/spelleffects.cpp 476-502: on the player alone (anyone else: Flag_Invalid); while a script
 *    has disabled teleporting (DisableTeleporting: aw_story.h AW_CONTROL_TELEPORTING) nothing happens and the player
 *    who cast it is told the game's line sTeleportDisabled; else World::teleportToClosestMarker with the object
 *    "divinemarker" (Divine Intervention, effect 62) or "templemarker" (Almsivi Intervention, effect 63);
 *  - apps/openmw/mwworld/worldimp.cpp 3323-3337: the player put at the marker's place and facing (ActionTeleport,
 *    nobody taken along); no marker found: nothing happens;
 *  - worldimp.cpp 3176-3230 getClosestMarker: outdoors from where the player stands (player.cpp 463-467 keeps the last
 *    known exterior place every frame); in an interior through the doors, cell by cell: the build does that search
 *    for every interior cell (tools/intervention_markers.py) and writes the marker it reaches;
 *  - worldimp.cpp 3232-3300 getClosestMarkerFromExteriorPosition: the smallest square ring of exterior grid cells
 *    (8192 units a cell) around the place's cell, a marker in that cell at once; on the ring the first met going from
 *    its south-west corner east, then north, west and south (AW_InterventionRing).
 * The table id1/intervention-markers.txt (tools/intervention_markers.py has its form) is read only when such an effect
 * lands: about twenty lines and one room line, nothing of it kept. They land through the Recall's own route
 * (aw_scene.c AW_SceneSpellRecall: the sounds heard first, no followers), from a cast spell or power, a scroll, an
 * enchanted item or a potion alike (aw_mwhost.c AW_MwscriptLandFrom; a failed cast lands nothing).
 * aw_intervention_rules.c: the rules and the table's reading, no engine dependencies (host-tested,
 * tests/aga_intervention_test.c); the landing: aw_spellmark.c AW_SpellInterventionLand. */
#ifndef AW_INTERVENTION_H
#define AW_INTERVENTION_H
#include <stdio.h>

#define AW_EFFECT_DIVINE_INTERVENTION 62
#define AW_EFFECT_ALMSIVI_INTERVENTION 63

#define AW_INTERVENTION_FILE "intervention-markers.txt"
#define AW_INTERVENTION_MAGIC "AWIM1"
#define AW_INTERVENTION_CELL 8192.0f          /* original units a grid cell */
#define AW_INTERVENTION_BOUND 2000000.0f      /* original coordinates, as dbg tp X Y Z */
#define AW_INTERVENTION_LINE 200              /* a line with its end */
#define AW_INTERVENTION_MAP 16                /* a map name: 1..15 letters */
#define AW_INTERVENTION_CELLNAME 64           /* an original cell name */
#define AW_INTERVENTION_MARKERS 62            /* the room lines' letters name at most so many */
#define AW_INTERVENTION_ROOM_BYTES 3          /* a room line: the Divine letter, the Almsivi letter, the line end */

typedef struct {
    int kind;                                 /* 'D' a Divine marker (an Imperial shrine), 'T' a Tribunal Temple one */
    unsigned long reference;                  /* the marker's reference in the masters */
    int outdoors;                             /* 1: it stands in an exterior cell (the ring search may pick it) */
    float at[2];                              /* its original x y */
    char map[AW_INTERVENTION_MAP];            /* where it lands: "global", a room map, or "-" (this image does not
                                                 hold that place) */
    float point[3];                           /* "global": the original coordinates of the feet; a room: its units */
    float yaw;                                /* the facing, the engine's yaw */
    char cell[AW_INTERVENTION_CELLNAME];      /* the cell's name, for the console */
} aw_intervention_marker_t;

/* 'D' for Divine Intervention (62), 'T' for Almsivi Intervention (63), 0 for any other effect. */
int AW_InterventionKind(int effect);
/* What EFFECT does as it lands: ON_PLAYER (it landed on the player), ALLOWED (teleporting is not disabled). */
enum {AW_INTERVENTION_NOTHING,AW_INTERVENTION_INVALID,AW_INTERVENTION_REFUSED,AW_INTERVENTION_GO};
int AW_InterventionAction(int effect,int on_player,int allowed);
/* The exterior grid cell of an original coordinate: floor(V / 8192). */
long AW_InterventionGrid(float v);
/* The ring of a marker DX, DY grid cells from the search's cell: *SIZE (may be NULL) twice the larger distance; the
 * return is its place along the ring, counted from the south-west corner along the south edge east, the east edge
 * north, the north edge west and the west edge south. */
long AW_InterventionRing(long dx,long dy,long *size);
/* The ring search: Start, then Offer every exterior marker of the kind in the table's order (INDEX, its original
 * X Y; FROM_X FROM_Y the place's grid cell): 1 when it is the best so far (a smaller ring, or the same ring and an
 * earlier place; the first met keeps a tie, and a marker in the place's own cell is never replaced). */
typedef struct {int index;long size,place;} aw_intervention_best_t;
void AW_InterventionBestStart(aw_intervention_best_t *best);
int AW_InterventionBestOffer(aw_intervention_best_t *best,int index,long from_x,long from_y,float x,float y);
/* A marker line without its line end ("D|T REF O X Y|MAP|LX LY LZ|YAW|CELL") into M: 1 a marker, -1 a bad line. */
int AW_InterventionParseMarker(const char *line,aw_intervention_marker_t *m);
/* A presented district line "P BX BY SX SY NUMBER": 1 (BOX: bx by sx sy, NUMBER the cell's), 0 not such a line, -1 bad. */
int AW_InterventionParseDistrict(const char *line,long box[4],long *number);
/* A room line's letter: the marker index it names (0..61), -1 for "-" or anything else; and back ('-' for none). */
int AW_InterventionLetterIndex(int letter);
int AW_InterventionIndexLetter(int index);
/* THE LOOKUP, in the table open at F (its first byte at BASE): the marker the effect of KIND ('D' or 'T') takes the
 * player to, into OUT. OUTDOORS 1: from the exterior grid cell GX GY the player stands in (AW_InterventionGrid of the
 * original coordinates, as the debug HUD's CELL shows it; by the ring search; a cell of a presented district's block
 * searches from that district's interior cell instead); 0: from interior cell number ROOM (the build's door search).
 * HOW (may be NULL): AW_INTERVENTION_BY_RING, _BY_ROOM or _BY_DISTRICT; ROOM_USED (may be NULL): the interior cell
 * number the search started from (0 by the ring). Returns the marker's index, -1 when none is found (no marker of the
 * kind, a room with none, an unknown room), -2 when the table is damaged. */
enum {AW_INTERVENTION_BY_RING=1,AW_INTERVENTION_BY_ROOM=2,AW_INTERVENTION_BY_DISTRICT=3};
int AW_InterventionFind(FILE *f,long base,int kind,int outdoors,long gx,long gy,long room,
                        aw_intervention_marker_t *out,int *how,long *room_used);

/* ---- aw_spellmark.c ---- */
/* EFFECT (Divine or Almsivi Intervention) landed: on the player (ON_PLAYER), cast by him (BY_PLAYER: told when it is
 * refused). 1 when it landed (the player is on his way, it was refused, or no marker was found); 0 when it does nothing
 * (not on the player, another effect). The player arrives when the load is ready. */
int AW_SpellInterventionLand(int effect,int on_player,int by_player);
/* dbg mark spell's lines for them: where each would take the player from here, and the counts since the start. */
void AW_SpellInterventionReport(void);
/* ---- aw_mwhost.c ---- */
/* The engine's summon look on the player once the move has brought him there (OpenMW: VFX_Summon_end on the caster,
 * spelleffects.cpp 486-497): armed here, played by the host's frame on arrival, dropped by New Game. */
void AW_MwscriptArrivalFlash(void);
#endif
