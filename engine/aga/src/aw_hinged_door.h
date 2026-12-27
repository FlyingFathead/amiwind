/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_HINGED_DOOR_H
#define AW_HINGED_DOOR_H
/* Ordinary hinged doors: placed DOOR records without a destination
 * (aw_hinged_door.c, the builder's id1/hinged-doors.txt). Needs quakedef.h. */

/* The turn of an open door and its speed (rule from OpenMW
 * apps/openmw/mwworld/worldimp.cpp World::rotateDoor: the reference's Z
 * rotation goes from its placed value to +90 degrees at 90 degrees a second).
 * Morrowind's Z rotation is clockwise seen from above and the converted yaw is
 * its negative, so an opening door's yaw falls by 90. */
#define AW_HINGE_OPEN_DEGREES 90.f
#define AW_HINGE_DEGREES_PER_SECOND 90.f

/* Table row flags, written by the builder (tools/prepare_door_audio.py). */
#define AW_HINGE_LOCKED 1	/* a lock level above 0 or a key (OpenMW CellRef: content files) */
#define AW_HINGE_KEY 2		/* the reference names a key (KNAM) */
#define AW_HINGE_TRAP 4		/* the reference names a trap spell (TNAM) */
#define AW_HINGE_SCRIPT 8	/* the DOOR record has a script (not run) */

/* Story rules on a hinged door (aw_opening.c AW_OpeningHingedStory, the
 * census hall door): the hook answers -1 for a reference it has no rule for.
 *   LOCK     0 the story has unlocked it, 1 the story keeps it locked (in
 *            place of the table's lock flag)
 *   REFUSED  a use while it is locked (the locked sound plays as well)
 *   OPEN     it starts to open; CLOSED it has come back shut
 *   SPAWN    1 when it stands open as its map spawns (a saved state) */
#define AW_HINGE_STORY_LOCK 0
#define AW_HINGE_STORY_REFUSED 1
#define AW_HINGE_STORY_OPEN 2
#define AW_HINGE_STORY_CLOSED 3
#define AW_HINGE_STORY_SPAWN 4
extern int (*aw_hinged_story)(unsigned ref,int event);
int AW_OpeningHingedStory(unsigned ref,int event);
/* What the player reads when a turning door holds against them. The original
 * game holds the door without a word (OpenMW World::rotateDoor; no game
 * setting or script says anything); the words are AmiWind's, the ones the
 * census hall door's story rule used before it became a hinged door. */
#define AW_HINGE_HELD_TEXT "The door is obstructed. Step aside."

void AW_HingedDoorInit(void);
/* The LockedDoor sound to the player (not at a door): 1 when played. */
int AW_HingedDoorLockedSound(void);
/* A new map: forget the doors of the last one (aw_scenery.c AW_SceneryBegin). */
void AW_HingedDoorMapBegin(void);
/* The map's entities exist: take its door edicts (aw_scene.c, after spawn). */
void AW_HingedDoorSpawn(void);
/* One server frame: turn the moving doors. No work while none moves. */
void AW_HingedDoorTick(double seconds);
/* The use key and the prompt: the hinged door under the crosshair. */
int AW_HingedDoorUse(void);
int AW_HingedDoorHint(const char **name,const char **action);
/* HUD-TEXTS-OVERLAP-67: how far along the view (map units from the eye) the aimed door lies, -1 when none */
float AW_HingedDoorAimDistance(void);
/* 1: this func_wall must stay an edict (aw_scenery.c capture). */
int AW_HingedDoorProtect(edict_t *e);
/* Table lookup by reference number: the row, -1 none (also for host tests). */
int AW_HingedDoorRow(unsigned reference);
/* Object state (v0.0.51): the game data's lock level of a placed door, -1 when it is not one; and the scripts'
 * lock (aw_mwhost.c sets it: the level the scripts left, ORIGINAL when none). */
int AW_HingedDoorOriginalLock(unsigned reference);
extern int (*aw_object_lock_level)(unsigned reference,int original);
/* CELL-CHANGES-59 slice 2 (aw_mwhost.c sets them; NULL in builds and tests without it):
 *   aw_object_lock  a lock change kept like a script's: LOCK 1 Lock LEVEL (-1 the level it had last), 0 Unlock. The
 *                   player's key unlocks the door it opens (OpenMW 0.51 mwclass/door.cpp: the key unlocks the
 *                   reference); dbg door lock / unlock on the door under the crosshair.
 *   aw_door_open    a door's pose on the world change list: SET 1 open, 0 closed, -1 asks (1 open). A door recorded
 *                   open stands open when its map or placement comes back, before and after a save. */
extern int (*aw_object_lock)(unsigned reference,int lock,int level);
extern int (*aw_door_open)(unsigned reference,int set);
int AW_ObjectLock(unsigned reference,int lock,int level);
/* DEBUG-GOD-LOCKED-DOORS-51: a load door's lock (the table's K rows; aw_scene.c through aw_load_door_lock).
 * USE 0: 1 when locked now; USE 1: the player's use, 1 = refused (LockedDoor played), 0 = through (unlocked,
 * the key, god mode with AW_DOOR_GOD_TEXT in the message box, dbg doorlocks off). */
int AW_HingedDoorLoadLock(unsigned reference,int use);
/* TRAPS-WHEN-OPENED-63: the trapped doors and containers (the T rows). Spell: the armed trap's spell id, NULL none
 * (no trap, used up or disarmed). Spring: the player's use of a trapped object: its spell cast on the player through
 * aw_trap_cast (aw_mwhost.c), the trap used up; 1 when it sprang (the use is spent: the object does not open). Disarm:
 * the trap gone without a cast (the object's key). Counts: rows, sprung, disarmed, sprung without a cast. */
const char *AW_TrapSpell(unsigned reference);
int AW_TrapSpring(unsigned reference);
void AW_TrapDisarm(unsigned reference);
void AW_TrapCounts(unsigned long out[4]);
extern int (*aw_trap_cast)(const char *spell);
extern int (*aw_trap_spring)(unsigned reference);   /* aw_inventory.c; set by AW_HingedDoorInit */
/* The maintainer's words (25 October 2026). */
#define AW_DOOR_GOD_TEXT "God mode used to enter a locked door"
/* Activation: a script that reads OnActivate takes the use (aw_mwhost.c sets it); its Activate opens the door. */
extern int (*aw_hinged_intercept)(unsigned reference);
int AW_HingedDoorActivate(unsigned reference);
/* CHIM placements (chim/chim_chunks.c, through chim_hinged_door): 1 when the
 * reference is a hinged door; *yaw gets its current pose. */
int AW_HingedDoorPlacement(unsigned pid,unsigned reference,const float *origin,float radius,float *yaw);
void AW_HingedDoorRecentre(const float *d);
/* WANDER-DOOR-RULE-66 (the residents' door rule, aw_ambient.c): the current map's hinged doors. AW_HingedDoorCount:
 * how many; AW_HingedDoorShut: 1 with door I's origin (the placement's, map units, its hinge) and reference when it
 * stands shut and still (OpenMW 0.51 obstacle.cpp leaves out a door that moves or is not at its placed rotation). */
int AW_HingedDoorCount(void);
int AW_HingedDoorShut(int i,float origin[3],unsigned *reference);
/* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74 (the debug walker, aw_interact.c): a hinged door of the current map in the way of a
 * move. A room's door is a CHIM placement with no entity, so the map's own trace meets the world there; this asks each
 * door's own collision. AW_HingedDoorInWay: 1 with the door the move of the box MINS..MAXS from START to END meets
 * first: where along it (FRACTION; 0 when the box starts in it), its reference, hinge and name; how far it is open
 * (AMOUNT, degrees), its turn (DIR +1 opening, -1 closing, 0 still) and HELD while it holds against the player in its
 * swing; its lock now (LOCKED, LEVEL, ORIGINAL; STORY_LOCK when the story keeps its lock: the census hall door); its
 * key's id ("" none) and whether the player carries it; PASSES: the player's use gets through its lock now (not locked,
 * or its key carried, god mode, or the player hidden from the world; never past the story's lock, as use_door); TRAP its armed trap's spell ("" none)
 * and TRAPPED when his use would spring it (the key of a locked door disarms it first). Read only: nothing is used,
 * unlocked, sprung or said. AW_HingedDoorPose: 1 with door REFERENCE's AMOUNT, DIR and HELD when it is on this map. */
typedef struct {
    unsigned reference;
    float origin[3],fraction,amount;
    int dir,held,locked,level,original,story_lock,key_carried,passes,trapped;
    char name[32],key[48],trap[48];
} aw_hinged_way_t;
int AW_HingedDoorInWay(const float start[3],const float mins[3],const float maxs[3],const float end[3],
                       aw_hinged_way_t *out);
int AW_HingedDoorPose(unsigned reference,float *amount,int *dir,int *held);
/* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74 (dbg interact, dbg tp id): hinged door REFERENCE of this map measured by its
 * leaf as it stands now: CENTRE and the three half axes AXIS[k] of its model's own bounds turned by its present pose
 * (aw_listbox.h AW_BoxAim's oriented box): a room's or a frame's placement through aw_chim_door_model, an edict's by its
 * brush model and its yaw (pose: only the yaw turns). 1 found, 0 not a door of this map or not measurable. The tools
 * measured a room's hinged door by its placement's drawn box, which the room grows into the square round the hinge that
 * holds every pose (chim_room.c), on both sides of the doorway: in Andrano Ancestral Tomb the door 332329
 * (in_velothismall_ndoor_01, hinge at local 656 1217 3312, closed yaw 90, its leaf x 624..656, y 1215..1217, z
 * 3312..3360) was judged '0 from the eye' from beside the doorway, inside the square, at
 * map ri8c361151ce, Interior, base game, local 678 1243 3328, facing SW 221, tilt -24 (v0.0.74-dev5), and its aim
 * points lay over the square, none on the leaf. */
int AW_HingedDoorBox(unsigned reference,float centre[3],float axis[3][3]);

/* Scripted movers (WORLD-BUTTONS-62): the table's M rows, the references a script moves (Move, MoveWorld, SetPos,
 * SetAtStart) that the CHIM world draws as placements without an entity, the Ghostgate portcullises first.
 *   AW_MoverPlacement  the frames' door hook asks (AW_HingedDoorPlacement): 1 for a mover, which keeps its pid and,
 *                      when moved already, is put where the scripts left it on the next tick
 *   AW_MoverShift      the scripts move it by D (map units): 1 when it is a mover (its placement moves when loaded)
 *   AW_MoverAtStart    back where the game data placed it (SetAtStart): 1 when it is a mover
 *   AW_MoverReset      every mover back at its start (New Game, a loaded game)
 *   AW_MoverCount      rows in the table; AW_MoverMoved: movers away from their start now */
int AW_MoverPlacement(unsigned pid,unsigned reference);
int AW_MoverShift(unsigned reference,const float *d);
int AW_MoverAtStart(unsigned reference);
/* where the mover stands now (its loaded placement, map units): 1 found (WORLD-BUTTONS-62 round two, console GetPos) */
int AW_MoverOrigin(unsigned reference,float *out);
/* SetPos: axis K (0-2) of the mover to VALUE (map units) from where it stands now, the others kept; 1 when done (its
 * placement loaded). SETPOS-MOVER-NO-ENTITY-68: the Forgotten Sewer's floating crates. */
int AW_MoverSetAxis(unsigned reference,int k,float value);
/* Rotate / RotateWorld: turn by D (Quake angles: pitch, yaw, roll); SetAngle: Quake angle K to VALUE (its placement
 * loaded). 1 when it is a mover (and, for SetAngle, done). SetAtStart and AW_MoverReset undo turns too. */
int AW_MoverTurn(unsigned reference,const float *d);
int AW_MoverSetAngle(unsigned reference,int k,float value);
/* Saved games: the AWMV block of the movers away from their start (bytes written, -1 no room) and its import
 * (bytes read, -1 unreadable; rows of other game data left out). */
int AW_MoverExport(unsigned char *out,int capacity);
int AW_MoverImport(const unsigned char *p,int bytes);
void AW_MoverReset(void);
int AW_MoverCount(void);
int AW_MoverMoved(void);
/* ROUTE-SWITCH-PRESS-77: the scripted moves that moved a mover so far (a shift, a turn, a SetAtStart that put it back);
 * a waypoint walk's USE waits until it stops growing (what the switch set going stands still) */
unsigned long AW_MoverMotion(void);
#define AW_MOVER_RELINK 32.f   /* map units of travel between two relinks of a moving placement's efrags */

#endif
