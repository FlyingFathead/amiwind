/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_TRACKPLAY_H
#define AW_TRACKPLAY_H
/* Animated world objects in a CHIM room (aw_trackplay.c, ENDGAME-CHAMBER-COLLAPSE-63). The rules have no engine
 * dependencies outside the host block at the end of aw_trackplay.c, so tests/aga_trackplay_test.c runs them on the host
 * with AW_TRACKPLAY_HOST_TEST defined. */

#define AW_TRACKPLAY_PARTS 96       /* placements of parts and their tiles in one room (the chamber: 16 and their tiles) */
#define AW_TRACKPLAY_OBJECTS 4      /* animated objects in one room (the chamber: 2) */
#define AW_TRACKPLAY_STILL 0xFFFF   /* a row's mover number for the object's still part */
#define AW_TRACKPLAY_ROW 12         /* tools/object_movers.py ROW: u32 part number, u32 object reference, u16 mover, u16 flags */
#define AW_TRACKPLAY_SOLID 1        /* a row's flag: the part collides with its own faces, which move with it (the
                                     * placement's collision turns and moves with the placement: chim_room.c TurnPlace,
                                     * ShiftPlace); an actor or a body left with nothing under it falls by aw_fall.c */

/* What the module asks of the engine (AW_TrackInit sets the engine's; a host test sets its own):
 *   origin   placement PID's origin into OUT: 1, 0 none (aw_chim_place_origin)
 *   turn     placement PID turned by D (pitch, yaw, roll degrees); NOW (may be NULL) gets its angles after: copies turned
 *            (aw_chim_place_turn; with D zero it only reads the angles)
 *   shift    placement PID moved by D, its efrags relinked when RELINK (aw_chim_place_shift)
 *   now      the game's clock in seconds (it stands still in the menus)
 *   get/set  the named fact ID (aw_state; the fact aw_objpose.h names: "amiwind:pose:<reference>")
 *   sound    the SOUN record ID played once at AT (KEY: a channel key of the object's own, below 8 x AW_TRACKPLAY_OBJECTS) */
typedef struct {
    int (*origin)(unsigned pid,float *out);
    int (*turn)(unsigned pid,const float *d,float *now);
    int (*shift)(unsigned pid,const float *d,int relink);
    double (*now)(void);
    long (*get)(const char *id);
    void (*set)(const char *id,long value);
    void (*sound)(const char *id,const float *at,int key);
} aw_trackplay_host_t;

void AW_TrackPlaySetHost(const aw_trackplay_host_t *host);
/* The room's track file as the room loads (chim_room.c through chim_room_track, before its placements are read; NULL:
 * none, or the room went). The bytes stay the caller's while the room is loaded. */
void AW_TrackRoom(const unsigned char *data,long bytes);
/* The frames' door hook (aw_hinged_door.c AW_HingedDoorPlacement): 1 when the placement is a part of an animated
 * object (or a tile of one), so it is a mover. */
int AW_TrackPlacement(unsigned pid,unsigned reference,const float *origin);
/* MWScript PlayGroup on an object without an entity (aw_mwhost.c): 1 when it is an animated object of the loaded room
 * and GROUP is its own (the track's: death1); its movers start now and the fact keeps that it played. */
int AW_TrackPlay(unsigned reference,const char *group);
/* One server frame (aw_hinged_door.c AW_HingedDoorTick): the playing objects' parts where their tracks say, their
 * sound keys as they pass; a room that has just loaded puts an object that has played at its last frame. */
void AW_TrackTick(void);
/* A new map: the last room's objects are forgotten. New Game, a loaded game (AW_TrackStop): nothing plays on, and the
 * facts (the world's own) are looked at again. */
void AW_TrackMapBegin(void);
void AW_TrackStop(void);
/* objects, parts, plays, misses, sound keys played, put at the last frame on a load, part rows over the table, moves
 * of solid parts (their collision with them) */
#define AW_TRACKPLAY_COUNTS 8
void AW_TrackCounts(unsigned long out[AW_TRACKPLAY_COUNTS]);
void AW_TrackInit(void);
/* aw_mwhost.c: a sound of the script file's sound rows, by its id, at a point (the engine host's sound keys) */
int AW_MwscriptSoundAt(const char *id,const float *at,int key);
#endif
