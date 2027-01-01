/* SPDX-License-Identifier: GPL-2.0-or-later
 * CHIM interiors (docs/chim/INTERIOR_STORE.md): a room map whose worldspawn
 * names "_chim_room" "<room>" takes its placements from the room record
 * <store>/rooms/<room>.crm. As in the original game a room loads on its own:
 * under the loading plaque (SV_SpawnServer, chim_world.c MapBeginWork) the
 * record is read, every model it lists is loaded whole from the store with
 * its textures (chim_models.c, into the map's zone and the cache banks; a
 * room they do not fit grows into the free Fast RAM and the Hunk's rest,
 * ChimRoom_Begin) and locked, and every
 * placed record becomes a run-time placement. Nothing streams while the room
 * runs: no terrain, no frames, no chunk ring. The client links each placement
 * into the room map's own world with efrags (as ChimChunks_Link does), the
 * server collides with them through the placed collision path
 * (ChimChunks_ClipPlace: the piece table, then the turned or yawed model).
 * Everything goes at the next map (chim_world.c MapEnd).
 */
#include "quakedef.h"
#include "chim_local.h"
#include "chim_handles.h"
#include "aw_activate.h"
#include "aw_water.h"
#include <stdint.h>

extern efrag_t	**lastlink;
extern vec3_t	r_emins, r_emaxs;
extern entity_t	*r_addent;
extern mnode_t	*r_pefragtopnode;
void R_SplitEntityOnNode (mnode_t *node);

static struct
{
	int				on;
	char			name[CHIM_ROOM_NAME_CHARS+1];
	chim_user_t		block;			/* the record, the placements, their matrices, the model list */
	chim_user_t		track;			/* rooms/<room>.awt: its animated objects (aw_trackplay.c), when it has any */
	chim_place_t	*places;
	float			*rot;			/* 9 floats per placement */
	const byte		*records;		/* the placed records in the block (each one's reference at +4), for hiding one */
	chim_model_t	**model;		/* by the record's model list */
	int				count, models;
	vec3_t			mins, maxs;		/* the drawn boxes of every placement */
	model_t			*link_world;	/* the client map its efrags were made in */
	int				linked, efrags, waiting;
	long			water_moves, water_relinked;	/* the water plane's moves, the placements linked again (ChimRoom_WaterMoved) */
	int				doors;			/* hinged door placements (aw_hinged_door.c) */
	long			bytes, model_bytes;
	double			seconds;
} room;

int ChimRoom_Active (void)
{
	return room.on;
}

/* rooms loaded since the start (RoomLoad): aw_objpose.c tells a new load by it (ChimRoom_Loaded) */
static unsigned long	room_loads;

/* Placement i's yaw: its entity (drawn), its sine and cosine (the yaw
 * collision path) and its matrix (the turned and piece-table paths). */
static void RoomYaw (int i, float yaw)
{
	chim_place_t *p = &room.places[i];
	p->ent.angles[YAW] = yaw;
	Q_SinCosDeg (yaw, &p->s, &p->c);
	ChimPlaced_AnglesMatrix (p->ent.angles, (float (*)[3])(room.rot + 9*i));
}

/* Hinged doors in a CHIM room (aw_hinged_door.c through ChimChunks_DoorYaw):
 * the door placement pid gets the yaw. Its box holds every pose, so its
 * efrags and the collision broadphase stay as they are. Returns 1 when pid is
 * a door of this room. */
int ChimRoom_DoorYaw (unsigned pid, float yaw)
{
	int i;
	if (!room.on)
		return 0;
	for (i=0 ; i<room.count ; i++)
		if (room.places[i].pid == pid && (room.places[i].flags & CHIM_PLACE_HINGED))
		{
			RoomYaw (i, yaw);
			return 1;
		}
	return 0;
}

/* Scripted movers (WORLD-BUTTONS-62; aw_hinged_door.c through
 * aw_chim_place_shift): every copy of placement pid moves by d with its drawn
 * box, in a CHIM room or in the frame's chunks (owner and reach copies,
 * active or only loaded); the room's or chunk's box grows to hold it (the
 * collision broadphase). A mover carries CHIM_PLACE_HINGED: the frames' door
 * hook (AW_HingedDoorPlacement) answers 1 for it, so its box holds every yaw
 * and the records' reader needs nothing new. RELINK 1 (a frame): its efrags
 * move too, through ChimChunks_GonePid (out now, linked again by the
 * reconcile at the new box); the host asks for it every AW_MOVER_RELINK units
 * of travel and at the end of a move. Returns the copies moved. Kept here,
 * not in chim_chunks.c, so the world's build key does not change. */
static void ShiftPlace (chim_place_t *p, const float *d, vec3_t mins, vec3_t maxs)
{
	int k;
	VectorAdd (p->ent.origin, d, p->ent.origin);
	VectorAdd (p->mins, d, p->mins);
	VectorAdd (p->maxs, d, p->maxs);
	for (k=0 ; k<3 ; k++)
	{
		if (p->mins[k] < mins[k]) mins[k] = p->mins[k];
		if (p->maxs[k] > maxs[k]) maxs[k] = p->maxs[k];
	}
}

/* Scripted movers turned (WORLD-BUTTONS-62 part 2: Rotate, RotateWorld and
 * SetAngle on the cranks, bar doors and Dwemer doors): every copy of pid turns
 * by d (Quake angles: pitch, yaw, roll) with its collision (yaw sine and
 * cosine, the placed records' matrix); the first turn makes its box hold every
 * pose (the farthest corner's distance on every axis; CHIM_PLACE_TURNED) and
 * relinks it once. NOW (may be NULL) gets the angles of the first copy found.
 * Returns the copies turned. A frame's older records (no matrix) turn about
 * yaw only. */
static void TurnPlace (chim_place_t *p, float *rot, const float *d, vec3_t mins, vec3_t maxs)
{
	int k;
	VectorAdd (p->ent.angles, d, p->ent.angles);
	Q_SinCosDeg (p->ent.angles[YAW], &p->s, &p->c);
	if (rot)
		ChimPlaced_AnglesMatrix (p->ent.angles, (float (*)[3])rot);
	if (!(p->flags & CHIM_PLACE_TURNED))
	{
		float r = 0, x;
		for (k=0 ; k<3 ; k++)
		{
			x = p->maxs[k] - p->ent.origin[k] > p->ent.origin[k] - p->mins[k] ?
				p->maxs[k] - p->ent.origin[k] : p->ent.origin[k] - p->mins[k];
			r += x*x;
		}
		r = (float)sqrt (r);
		for (k=0 ; k<3 ; k++)
		{
			p->mins[k] = p->ent.origin[k] - r;
			p->maxs[k] = p->ent.origin[k] + r;
			if (p->mins[k] < mins[k]) mins[k] = p->mins[k];
			if (p->maxs[k] > maxs[k]) maxs[k] = p->maxs[k];
		}
		p->flags |= CHIM_PLACE_TURNED;
	}
}

/* CHIM-GONE-LIST-64-CAP-68: 1 while pid's placement is gone (taken or disabled): a mover's relink (out, then back)
 * leaves such a placement out, never brings it back (chim_chunks.c) */
int ChimChunks_GoneNow (unsigned pid);

/* MWSCRIPT-ROTATE-NO-ENTITY-59 (v0.0.70): the index of the loaded room's mover (or door) placement PID, -1 none. A room
 * record numbers its placements in order (tools/chim/interior.py: the pid is the index), so one look finds it; a
 * record that does not is searched. A script turns or tests the same placement every frame: no search of the room's
 * placements for each call (a room with a dozen swinging signs would search it a dozen times a frame). */
static int RoomPid (unsigned pid)
{
	int i;
	if (pid < (unsigned)room.count && room.places[pid].pid == pid)
		i = (int)pid;
	else
		for (i=0 ; i<room.count && room.places[i].pid != pid ; i++)
			;
	return i < room.count && (room.places[i].flags & CHIM_PLACE_HINGED) ? i : -1;
}

/* MWSCRIPT-ROTATE-NO-ENTITY-59, the outdoor half (v0.0.70): the frames' copies of the placements the movers' hooks
 * take (CHIM_PLACE_HINGED: the hinged doors, the door table's M rows, the placements a script adopted, below), as pid,
 * chunk entry and record, ascending by pid (a placement's copies in the order of the loaded catalogues). Made by one
 * pass over the loaded catalogues when one has loaded since (chim_world.chunk_loads) or a placement was adopted; a
 * chunk that went since leaves rows that no longer check out (skipped). A script that turns its object every frame
 * (the swinging signs and lanterns of SignRotate: Vivec's cantons draw 80 of them, Balmora 39) then costs a binary
 * search a call, never a pass over every loaded placement (a town's active ring alone owns about 300; before, every
 * call of every mover searched them all). 512 x 8 = 4,096 bytes; a frame with more copies than that is searched as
 * before (counted). */
#define FRAME_COPIES 512
static struct {unsigned pid; unsigned short entry, record;} frame_copies[FRAME_COPIES];
static int frame_copy_count, frame_copies_over, frame_copies_ok, frame_copies_frames;
static unsigned long frame_copies_loads;
static const chim_entry_t *frame_copies_entries;
static unsigned long frame_index_made, frame_index_looks, frame_index_searches;

static void FrameIndex (void)
{
	int i, j, k, n = 0;
	frame_copies_over = 0;
	for (i=0 ; i<chim_frame.count && !frame_copies_over ; i++)
	{
		chim_entry_t *e = &chim_frame.entries[i];
		chim_chunk_t *c = e->chunk.data;
		if (e->state == CHIM_STATE_ABSENT || !c)
			continue;
		for (j=0 ; j<c->records ; j++)
		{
			unsigned pid = c->places[j].pid;
			if (!(c->places[j].flags & CHIM_PLACE_HINGED))
				continue;
			if (n == FRAME_COPIES)
			{
				frame_copies_over = 1;
				break;
			}
			/* in order of pid, a placement's copies as the catalogues hold them (a few dozen rows a frame) */
			for (k=n ; k>0 && frame_copies[k-1].pid > pid ; k--)
				frame_copies[k] = frame_copies[k-1];
			frame_copies[k].pid = pid;
			frame_copies[k].entry = (unsigned short)i;
			frame_copies[k].record = (unsigned short)j;
			n++;
		}
	}
	frame_copy_count = n;
	frame_copies_loads = chim_world.chunk_loads;
	frame_copies_entries = chim_frame.entries;
	frame_copies_frames = chim_frame.count;
	frame_copies_ok = 1;
	frame_index_made++;
}

/* The loaded copies of placement PID the movers' hooks take, one by one: FrameFirst, then FrameNext until NULL (its
 * chunk, and its record in *J). By the index; a frame whose copies do not fit it, by a pass over the catalogues. */
typedef struct {unsigned pid; int k, i, j, scan;} frame_cursor_t;

static void FrameFirst (frame_cursor_t *at, unsigned pid)
{
	int low = 0, high, mid;
	if (!frame_copies_ok || frame_copies_loads != chim_world.chunk_loads || frame_copies_entries != chim_frame.entries ||
		frame_copies_frames != chim_frame.count)
		FrameIndex ();
	at->pid = pid;
	at->i = at->j = 0;
	at->scan = frame_copies_over;
	if (at->scan)
	{
		frame_index_searches++;
		return;
	}
	frame_index_looks++;
	high = frame_copy_count - 1;
	while (low <= high)
	{
		mid = (low + high) / 2;
		if (frame_copies[mid].pid < pid)
			low = mid + 1;
		else
			high = mid - 1;
	}
	at->k = low;
}

static chim_chunk_t *FrameNext (frame_cursor_t *at, int *j)
{
	chim_entry_t *e;
	chim_chunk_t *c;
	if (at->scan)
	{
		for ( ; at->i<chim_frame.count ; at->i++, at->j=0)
		{
			e = &chim_frame.entries[at->i];
			c = e->chunk.data;
			if (e->state == CHIM_STATE_ABSENT || !c)
				continue;
			for ( ; at->j<c->records ; at->j++)
				if (c->places[at->j].pid == at->pid && (c->places[at->j].flags & CHIM_PLACE_HINGED))
				{
					*j = at->j++;
					return c;
				}
		}
		return NULL;
	}
	for ( ; at->k<frame_copy_count && frame_copies[at->k].pid == at->pid ; at->k++)
	{
		if (frame_copies[at->k].entry >= chim_frame.count)
			continue;
		e = &chim_frame.entries[frame_copies[at->k].entry];
		c = e->chunk.data;
		*j = frame_copies[at->k].record;
		/* its chunk went since (the next load makes the index again) */
		if (e->state == CHIM_STATE_ABSENT || !c || *j >= c->records || c->places[*j].pid != at->pid ||
			!(c->places[*j].flags & CHIM_PLACE_HINGED))
			continue;
		at->k++;
		return c;
	}
	return NULL;
}

int ChimMovers_Turn (unsigned pid, const float *d, float *now)
{
	int i, j, n = 0, grown = 0;
	frame_cursor_t at;
	chim_chunk_t *c;
	if (ChimRoom_Active ())
	{
		if ((i = RoomPid (pid)) < 0)
			return 0;
		TurnPlace (&room.places[i], room.rot + 9*i, d, room.mins, room.maxs);
		if (now)
			VectorCopy (room.places[i].ent.angles, now);
		return 1;
	}
	for (FrameFirst (&at, pid) ; (c = FrameNext (&at, &j)) != NULL ; )
	{
		if (!(c->places[j].flags & CHIM_PLACE_TURNED) && !grown)
		{
			/* out before the box grows (a gone one is out already and stays so: -1) */
			grown = ChimChunks_GoneNow (pid) ? -1 : 1;
			if (grown > 0)
				ChimChunks_GonePid (pid, 1);
		}
		TurnPlace (&c->places[j], c->rot ? c->rot + 9*j : NULL, d, c->mins, c->maxs);
		if (now && !n)
			VectorCopy (c->places[j].ent.angles, now);
		n++;
	}
	if (grown > 0)
		ChimChunks_GonePid (pid, 0);
	return n;
}

int ChimMovers_Shift (unsigned pid, const float *d, int relink)
{
	int i, j, n = 0;
	frame_cursor_t at;
	chim_chunk_t *c;
	if (ChimRoom_Active ())
	{
		if ((i = RoomPid (pid)) < 0)
			return 0;
		ShiftPlace (&room.places[i], d, room.mins, room.maxs);
		return 1;
	}
	relink = relink && !ChimChunks_GoneNow (pid);	/* a gone placement stays out: no relink of it */
	if (relink)
		ChimChunks_GonePid (pid, 1);
	for (FrameFirst (&at, pid) ; (c = FrameNext (&at, &j)) != NULL ; )
	{
		ShiftPlace (&c->places[j], d, c->mins, c->maxs);
		n++;
	}
	if (relink)
		ChimChunks_GonePid (pid, 0);
	return n;
}

/* WORLD-BUTTONS-62 round two: where the first loaded copy of mover pid stands
 * now (map units; the console's GetPos on a placement without an edict).
 * Returns 1 found. */
int ChimMovers_Origin (unsigned pid, float *out)
{
	int i, j;
	frame_cursor_t at;
	chim_chunk_t *c;
	if (ChimRoom_Active ())
	{
		if ((i = RoomPid (pid)) < 0)
			return 0;
		VectorCopy (room.places[i].ent.origin, out);
		return 1;
	}
	FrameFirst (&at, pid);
	if (!(c = FrameNext (&at, &j)))
		return 0;
	VectorCopy (c->places[j].ent.origin, out);
	return 1;
}

/* The trace against door placement pid alone (through ChimChunks_DoorClip):
 * the same placed collision path as every room placement. 0: not a door, or
 * out of the room now (taken, disabled, hidden by its pose: not solid, as a
 * frame's placement then; MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69: a disabled
 * trap hurts no one). */
int ChimRoom_DoorClip (unsigned pid, vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, trace_t *trace)
{
	int i;
	chim_place_t *p;
	if (!room.on || (i = RoomPid (pid)) < 0)
		return 0;
	p = &room.places[i];
	if (!p->linked || !p->ent.model)
		return 0;
	ChimChunks_ClipPlace (p, room.rot + 9*i, start, mins, maxs, end, trace);
	return 1;
}

/* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74 (chim_local.h): door placement pid of the room as it stands now, the same
 * placement ChimRoom_DoorClip clips (its drawn box is the square round its hinge that holds every pose, never this) */
int ChimRoom_DoorModel (unsigned pid, float origin[3], float mins[3], float maxs[3], float rot[3][3])
{
	int i;
	if (!room.on || (i = RoomPid (pid)) < 0 || !room.places[i].linked)
		return 0;
	return ChimChunks_PlaceModel (&room.places[i], room.rot + 9*i, origin, mins, maxs, rot);
}

/* MWSCRIPT-ROTATE-NO-ENTITY-59 / MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69 (v0.0.70): a script names a placement of the
 * loaded room that no M row of the door table lists (aw_hinged_door.c AW_MoverAdopt, AW_PlacementTouches; OpenMW 0.53
 * acts on any reference of the loaded cell): the placement of REFERENCE (the record's own form or its stable id,
 * RoomRefIs) nearest NEAR (map units; NULL: the first), with a model, becomes one the movers' hooks take by its pid
 * (CHIM_PLACE_HINGED: ChimMovers_Turn, ChimMovers_Shift, ChimMovers_Origin, ChimRoom_DoorClip; it is drawn and solid
 * as before, its box grows when it first turns). 1 and *PID; 0 none or no room. What a room load found is kept
 * (ROOM_REFS, the most recent; a miss too): a script asks every frame, the room's placements are searched once. */
#define ROOM_REFS 64
static int RoomRefIs (int, unsigned);	/* below, with ChimRoom_Hide */
static struct {unsigned reference; int index; unsigned long load;} room_refs[ROOM_REFS];
static int room_refs_next;
static unsigned long room_refs_searched, room_refs_adopted;

static int ChimRoom_Adopt (unsigned reference, const float *near, unsigned *pid)
{
	int i, k, best = -1;
	float d, nearest = 0;
	if (!room.on || !reference)
		return 0;
	for (k=0 ; k<ROOM_REFS ; k++)
		if (room_refs[k].load == room_loads && room_refs[k].reference == reference)
			break;
	if (k < ROOM_REFS)
		best = room_refs[k].index;
	else
	{
		room_refs_searched++;
		for (i=0 ; i<room.count ; i++)
		{
			chim_place_t *p = &room.places[i];
			vec3_t delta;
			if (!p->ent.model || !RoomRefIs (i, reference))
				continue;
			if (!near)
			{
				best = i;
				break;
			}
			VectorSubtract (p->ent.origin, near, delta);
			d = DotProduct (delta, delta);
			if (best < 0 || d < nearest)
			{
				best = i;
				nearest = d;
			}
		}
		k = room_refs_next;
		room_refs_next = (room_refs_next + 1) % ROOM_REFS;
		room_refs[k].reference = reference;
		room_refs[k].index = best;
		room_refs[k].load = room_loads;
	}
	if (best < 0)
		return 0;
	if (!(room.places[best].flags & CHIM_PLACE_HINGED))
	{
		room.places[best].flags |= CHIM_PLACE_HINGED;
		room_refs_adopted++;
	}
	*pid = room.places[best].pid;
	return 1;
}

static int ChimFrame_Adopt (unsigned reference, const float *near, unsigned *pid);	/* below, with RoomRefIs */
static unsigned long frame_maps;	/* maps ended (ChimRoom_End): what a frame's search found belongs to its map */

/* the hook aw_hinged_door.c asks (declared there): the placement the loaded room draws, else the loaded frame's */
static int ChimPlace_Adopt (unsigned reference, const float *near, unsigned *pid)
{
	return room.on ? ChimRoom_Adopt (reference, near, pid) : ChimFrame_Adopt (reference, near, pid);
}
int (*aw_chim_place_adopt)(unsigned reference, const float *near, unsigned *pid) = ChimPlace_Adopt;

static void SightForget (void);	/* below, with the sight clip */

/* aw_trackplay.c (AW_TrackInit sets it): the loading room's track file rooms/<room>.awt, its animated objects' parts
 * and tracks (ENDGAME-CHAMBER-COLLAPSE-63), handed over before its placements are read; NULL, 0 when it has none and
 * when it goes. Declared here and there, not in chim.h. */
void (*chim_room_track)(const unsigned char *data, long bytes);
/* d_fence.c (D_FenceInit sets it to D_FenceRelease; FENCE-LIST-FULL-ROOM-FACES-SOLID-72): the see-through list the room
 * grew goes with the room, before the next one loads (RoomLoad starts here). Declared here and there, not in chim.h. */
void (*chim_room_end_hook)(void);

void ChimRoom_End (void)
{
	int i;
	if (chim_room_end_hook)
		chim_room_end_hook ();
	if (chim_room_track)
		chim_room_track (NULL, 0);
	if (room.track.data)
	{
		ChimZone_Unlock (room.track.data);
		ChimZone_Free (&room.track);
	}
	frame_maps++;			/* a frame's index and its searches go with its map */
	frame_copies_ok = 0;
	SightForget ();			/* TREES-DEPTH-56: the sight's verdicts by model id are the store's */
	if (room.model)
		for (i=0 ; i<room.models ; i++)
			if (room.model[i])
				ChimZone_Unlock (room.model[i]);
	if (room.block.data)
	{
		ChimZone_Unlock (room.block.data);
		ChimZone_Free (&room.block);
	}
	memset (&room, 0, sizeof(room));
}

/* Why the last try failed (RoomLoad): ChimRoom_Begin says it once it gives up. */
static const char	*room_why;
/* The last ChimRoom_Begin's tries and the growth steps between them: each step follows a request the full zone
 * refused (the zone counts it failed), so a room that grew twice and loaded shows 2 failed requests with every model
 * in place (CHIM-ROOM-HEART-CHAMBER-LOAD-50); ChimRoom_Report says so. */
static int	room_tries, room_grown;
/* MEMORY-EMERGENCY-PURGE-64: the last ChimRoom_Begin ran out of room (ChimRoom_ShortOfMemory), the bytes its models need
 * (RoomPreGrow's estimate, or the record's block when even that found no room) and what the zone and banks gave */
static int	room_short;
static unsigned long	room_need, room_have;

/* chim_world.c RefuseRoom's (declared there too, not in chim_local.h: the header the builder's CHIM stages read keeps
 * its facts, so the world is not re-keyed) */
int ChimRoom_ShortOfMemory (unsigned long *need, unsigned long *have);
int ChimRoom_ShortOfMemory (unsigned long *need, unsigned long *have)
{
	int s = room_short;
	if (need)
		*need = room_need;
	if (have)
		*have = room_have;
	room_short = 0;
	return s;
}

static int Fail (const char *why)
{
	room_why = why;
	ChimRoom_End ();
	return 0;
}

static int RoomLoadWide (const char *name);

/* The room whole, under the loading plaque (RoomLoad). A try that finds the
 * zone full (its record, a model or one of their textures got no room: the
 * zone's failure count moved) lets go of what it loaded, the room grows by
 * the next step of chim_world.c Chim_RoomGrow (the free Fast RAM, then the
 * Hunk's rest; ROOM-AKULAKHAN-HEAP-52) and it is loaded again. A room that
 * fits loads once, as before. With nothing more to take, a room that loaded
 * with an untextured surface loads so once more; one that did not load is
 * refused (chim_world.c RefuseRoom). */
int ChimRoom_Begin (const char *name)
{
	unsigned long failures;
	int ok, full = 0, settle = 0;
	room_tries = room_grown = 0;
	room_short = 0;
	room_need = room_have = 0;
	for (;;)
	{
		failures = ChimZone_Failures (NULL);
		room_why = NULL;
		room_tries++;
		ok = RoomLoadWide (name);
		full = ChimZone_Failures (NULL) != failures;
		if (ok && (!full || settle))
			return 1;
		if (!full || settle)
			break;
		ChimRoom_End ();
		/* the models this try loaded (one may hold an untextured surface) go; textures stay cached */
		ChimZone_EvictKind (CHIM_KIND_MODEL, NULL);
		if (!Chim_RoomGrow (name))
		{
			if (!ok)
				break;
			settle = 1;
		}
		else
			room_grown++;
	}
	if (full)
	{
		/* MEMORY-EMERGENCY-PURGE-64: the zone refused it after every growth step: not enough memory, with the figures */
		chim_zone_stats_t s;
		ChimZone_Stats (&s);
		room_have = s.free_bytes + ((unsigned long)s.used_bytes > (unsigned long)s.locked_bytes
		                            ? (unsigned long)s.used_bytes - (unsigned long)s.locked_bytes : 0UL);
		room_short = 1;
		Con_Printf ("CHIM: room %s: not enough memory: its models need about %lu KiB, the zone and banks give %lu KiB\n",
			ChimFormat_RoomNameValid (name) ? name : "?", room_need/1024, room_have/1024);
	}
	Con_Printf ("CHIM: room %s: %s\n", ChimFormat_RoomNameValid (name) ? name : "?", room_why ? room_why :
		"it does not load");
	return 0;
}

/* ROOM-LOADS-THRICE-54: a room whose models clearly do not fit grows before its first try. The record's listed models
 * that are not resident are summed from the store index (their stored bytes plus a block's overheads) and set against
 * what the zone and the banks can give now (free plus unlocked, evictable blocks); while the need is larger, the room
 * grows by the next Chim_RoomGrow step. Before, Akulakhan's Chamber at 32 MB loaded every model three times (two tries
 * refused by the full zone, a grow after each) and on the slow preset outlasted the session's stall check. The tries
 * stay the fallback: a room the estimate passes but the zone refuses still grows and loads again. */
#define ROOM_PREGROW_MODEL_EXTRA	512		/* block header, chim_model_t past model_t, model_t, alignment */
static void RoomPreGrow (const char *name, const byte *file, long directory)
{
	unsigned long need = 0, have;
	chim_zone_stats_t s;
	int i;
	for (i=0 ; i<room.models ; i++)
	{
		unsigned id = ChimFormat_U32 (file + directory + 4*i);
		if (id < chim_world.models && !ChimModels_Find (id))
			need += (unsigned long)chim_world.model[id].bytes + ROOM_PREGROW_MODEL_EXTRA;
	}
	room_need = need;	/* MEMORY-EMERGENCY-PURGE-64: the figure the box gives when they do not fit */
	for (;;)
	{
		ChimZone_Stats (&s);
		have = s.free_bytes + ((unsigned long)s.used_bytes > (unsigned long)s.locked_bytes
		                       ? (unsigned long)s.used_bytes - (unsigned long)s.locked_bytes : 0UL);
		if (need <= have)
			return;
		Con_Printf ("CHIM: room %s: its models need about %lu KiB, the zone and banks give %lu KiB: grown before loading\n",
			name, need/1024, have/1024);
		if (!Chim_RoomGrow (name))
			return;
		room_grown++;
	}
}

/* The room's block: the record, the placements on a float's boundary after it, their matrices, the model pointers
 * (tools/chim/heap.py room_blocks counts the same). A host whose pointers are wider than a float (the native tests on
 * a 64-bit machine) aligns the placements and the model pointers up to a pointer's boundary, within this slack each: a
 * record of 4 mod 8 bytes left them misaligned there. On the Amiga a pointer is a float's size, so the slack is 0 and
 * the block is laid out and sized as before. */
#define ROOM_HOST_SLACK		((long)sizeof(void *) > (long)sizeof(float) ? \
				 (long)sizeof(void *) - (long)sizeof(float) : 0L)
#define ROOM_HOST_ALIGN(p)	(ROOM_HOST_SLACK ? (byte *)(((uintptr_t)(p) + sizeof(void *) - 1) & \
				 ~(uintptr_t)(sizeof(void *) - 1)) : (byte *)(p))

/* LOADING-PROGRESS-BAR-73: the loading screen's bar counts the room's models as they load (aw_ui.c AW_LoadBarCount, set
 * by screen.c SCR_Init; NULL without it): DONE of TOTAL, the reads inside each model move it on in between */
void (*chim_room_progress) (long, long);

static int RoomLoad (const char *name)
{
	char path[CHIM_PATH_CHARS+1];
	chim_pack_t pack;
	chim_header_t h;
	chim_room_t r;
	chim_record_t rec;
	byte head[CHIM_HEADER_BYTES + CHIM_ROOM_BLOCK_BYTES], *file;
	long size, budget;
	int i, j, k, step;
	double started = Sys_FloatTime ();

	ChimRoom_End ();
	if (!ChimFormat_RoomNameValid (name))
	{
		Con_Printf ("CHIM: room name \"%s\" refused: 1 to %ld of a-z, 0-9, _ and -\n", name ? name : "",
			(long)CHIM_ROOM_NAME_CHARS);
		room_why = "its name is refused";
		return 0;
	}
	strcpy (room.name, name);
	sprintf (path, "rooms/%s.crm", name);
	if (!Chim_PackOpen (&pack, path))
		return Fail ("no room record in the store");
	if (pack.bytes < (long)sizeof(head) || !Chim_PackRead (&pack, 0, head, sizeof(head)) ||
		!ChimFormat_Header (head, pack.bytes, "ROOM", &h))
	{
		Chim_PackClose (&pack);
		return Fail ("not a room record of a world format this engine reads");
	}
	/* One block: the file, then the placements, their matrices and the model
	 * list (the whole file is checked once it is read). */
	room.models = (int)ChimFormat_U32 (head + CHIM_HEADER_BYTES + 24);
	size = ((pack.bytes + 3) & ~3L) + (long)h.count*(long)sizeof(chim_place_t) + 9L*h.count*(long)sizeof(float) +
		(long)room.models*(long)sizeof(chim_model_t *);
	size += 2*ROOM_HOST_SLACK;	/* 0 on the Amiga */
	if (h.count > 65535 || room.models < 0 || room.models > 65535 || size > 0x7fffff00L ||
		!ChimZone_Alloc (&room.block, (int)size, CHIM_KIND_CHUNK, 0x7f10))
	{
		Chim_PackClose (&pack);
		if (size > 0 && size <= 0x7fffff00L && (unsigned long)size > room_need)
			room_need = (unsigned long)size;	/* MEMORY-EMERGENCY-PURGE-64: the record alone did not fit */
		return Fail ("no room in the zone for its record");
	}
	ChimZone_Lock (room.block.data);
	file = room.block.data;
	if (!Chim_PackRead (&pack, 0, file, pack.bytes) || !ChimFormat_Room (file, pack.bytes, &h, &r))
	{
		Chim_PackClose (&pack);
		return Fail ("its record does not check out");
	}
	Chim_PackClose (&pack);
	room.bytes = pack.bytes;
	/* The room's animated objects (ENDGAME-CHAMBER-COLLAPSE-63): its track file, in a block of its own after the
	 * record (tools/chim/room_zone.py walks the same order), before the placements are read, so the frames' door hook
	 * knows their parts. A room without one reads nothing more; a track file the zone has no room for fails the try
	 * as the record does (the room grows and loads again). */
	if (chim_room_track)
	{
		long tbytes = 0;
		sprintf (path, "rooms/%s.awt", name);
		if (Chim_PackOpen (&pack, path))
		{
			tbytes = pack.bytes;
			if (tbytes <= 0 || tbytes > 262144)
				tbytes = 0;
			else if (!ChimZone_Alloc (&room.track, (int)tbytes, CHIM_KIND_CHUNK, 0x7f11))
			{
				Chim_PackClose (&pack);
				if ((unsigned long)tbytes > room_need)
					room_need = (unsigned long)tbytes;
				return Fail ("no room in the zone for its track file");
			}
			else
			{
				ChimZone_Lock (room.track.data);
				if (!Chim_PackRead (&pack, 0, room.track.data, tbytes))
					tbytes = 0;
			}
			Chim_PackClose (&pack);
		}
		chim_room_track (tbytes ? (const unsigned char *)room.track.data : NULL, tbytes);
	}
	room.count = (int)h.count;
	if ((int)r.models != room.models)
		return Fail ("its record does not check out");
	/* The placements after the record's own bytes (room.bytes), never pack.bytes: the track file's open above clears
	 * the pack (Chim_PackOpen), so a room without a track file put its placements over its own record and failed its
	 * next placement check (ROOM-VAI000-PLACEMENT-MODEL-UNLISTED-72: every room in v0.0.72-dev6). */
	room.places = (chim_place_t *)ROOM_HOST_ALIGN (file + ((room.bytes + 3) & ~3L));
	room.rot = (float *)(room.places + room.count);
	room.model = (chim_model_t **)ROOM_HOST_ALIGN (room.rot + 9*room.count);
	room.records = file + h.data;
	if (room_tries == 1)
		RoomPreGrow (room.name, file, (long)h.directory);
	/* Every model whole, now: the plaque is up and nothing else loads. Each
	 * stays locked (its textures with it) until the next map. */
	if (chim_room_progress)
		chim_room_progress (0, room.models);
	for (i=0 ; i<room.models ; i++)
	{
		unsigned id = ChimFormat_U32 (file + h.directory + 4*i);
		chim_model_t *cm;
		if (id >= chim_world.models)
			return Fail ("a model id past the store's models");
		for (step=0 ; ; step++)
		{
			budget = 0x7fffffffL;
			k = ChimModels_Step (id, &budget);
			if (k)
				break;
			if (step > 1000000)
				return Fail ("a model load did not finish");
		}
		if (k < 0 || !(cm = ChimModels_Find (id)))
			return Fail ("a model of the store could not be loaded");
		ChimZone_Lock (cm);
		room.model[i] = cm;
		room.model_bytes += ChimZone_Size (cm);
		if (chim_room_progress)
			chim_room_progress (i + 1, room.models);
	}
	room.mins[0] = room.mins[1] = room.mins[2] = 1e30f;
	room.maxs[0] = room.maxs[1] = room.maxs[2] = -1e30f;
	for (i=0 ; i<room.count ; i++)
	{
		chim_place_t *p = &room.places[i];
		if (!ChimFormat_RecordPlaced (file + h.data + (long)i*CHIM_RECORD_BYTES_PLACED, &rec))
			return Fail ("a placed record does not check out");
		for (j=0 ; j<room.models && ChimFormat_U32 (file + h.directory + 4*j) != rec.model ; j++)
			;
		if (j == room.models)
			return Fail ("a placement names a model the record does not list");
		p->pid = rec.pid;
		p->flags = rec.flags;
		p->model = rec.model;
		p->owner = 0;
		VectorCopy (rec.origin, p->ent.origin);
		p->ent.angles[YAW] = rec.yaw;
		p->ent.angles[PITCH] = rec.pitch;
		p->ent.angles[ROLL] = rec.roll;
		ChimPlaced_AnglesMatrix (p->ent.angles, (float (*)[3])(room.rot + 9*i));
		p->ent.colormap = vid.colormap;
		p->ent.aw_light = ChimFormat_RecordLight (h.minor, rec.flags);
		p->ent.aw_tint = ChimFormat_RecordTint (h.minor, rec.flags);
		p->ent.model = &room.model[j]->model;
		Q_SinCosDeg (rec.yaw, &p->s, &p->c);
		for (k=0 ; k<3 ; k++)
		{
			p->mins[k] = rec.mins[k];
			p->maxs[k] = rec.maxs[k];
		}
		/* A hinged door (aw_hinged_door.c, the frames' hook): its present
		 * pose and a drawn box that holds every pose, so nothing is relinked
		 * while it turns. The record keeps the door's reference. */
		if (chim_hinged_door)
		{
			float radius = ChimChunks_HingeRadius (p), yaw = rec.yaw;
			if (chim_hinged_door (rec.pid, rec.ref, p->ent.origin, radius, &yaw))
			{
				p->flags |= CHIM_PLACE_HINGED;
				if (yaw != rec.yaw)
					RoomYaw (i, yaw);
				for (k=0 ; k<2 ; k++)
				{
					p->mins[k] = p->ent.origin[k] - radius;
					p->maxs[k] = p->ent.origin[k] + radius;
				}
				room.doors++;
			}
		}
		for (k=0 ; k<3 ; k++)
		{
			if (p->mins[k] < room.mins[k]) room.mins[k] = p->mins[k];
			if (p->maxs[k] > room.maxs[k]) room.maxs[k] = p->maxs[k];
		}
		p->linked = 1;
	}
	room.on = 1;
	room_loads++;
	room.seconds = Sys_FloatTime () - started;
	if (chim_debug.value)
		Con_Printf ("CHIM: room %s: %ld placements, %ld models (%ld KiB), record %ld bytes, %ld ms\n", room.name,
			(long)room.count, (long)room.models, room.model_bytes/1024, room.bytes, (long)(room.seconds*1000));
	return 1;
}

/* ROOM-FIRST-LOAD-SLOW-67: one try of the room, with more handles of the store's packs while it loads (chim_world.c
 * Chim_FilesWiden, chim_room_handles), back to the usual few when it ends, loaded or failed (Chim_FilesNarrow), so the
 * room's growth between two tries sizes its bank with them closed. */
static int RoomLoadWide (const char *name)
{
	int ok;
	Chim_FilesWiden ();
	ok = RoomLoad (name);
	Chim_FilesNarrow (ChimFormat_RoomNameValid (name) ? name : "?");
	return ok;
}

/* Client side, once per frame: once per client map, every placement linked
 * into the room map's world with its drawn box (R_AddEfrags would use the
 * model's unrotated bounds). */
static void LinkOne (chim_place_t *p)
{
	int before = aw_efrags_used;
	p->ent.efrag = NULL;
	p->leaves = 0;
	if (aw_efrags_used + CHIM_EFRAG_RESERVE/4 > chim_efrag_limit)
	{
		room.waiting++;
		return;
	}
	VectorCopy (p->mins, r_emins);
	VectorCopy (p->maxs, r_emaxs);
	r_addent = &p->ent;
	lastlink = &p->ent.efrag;
	r_pefragtopnode = NULL;
	R_SplitEntityOnNode (cl.worldmodel->nodes);
	p->ent.topnode = r_pefragtopnode;
	p->leaves = aw_efrags_used - before;
	room.efrags += p->leaves;
	room.linked++;
}

void ChimRoom_Link (void)
{
	int i;
	if (!room.on || cls.signon != SIGNONS || !cl.worldmodel || cl.worldmodel == room.link_world)
		return;
	room.link_world = cl.worldmodel;
	room.linked = room.efrags = room.waiting = 0;
	for (i=0 ; i<room.count ; i++)
	{
		room.places[i].ent.efrag = NULL;
		if (room.places[i].linked)		/* a taken or disabled placement stays out (ChimRoom_Hide) */
			LinkOne (&room.places[i]);
	}
	if (room.waiting)
		Con_Printf ("CHIM: room %s: %ld placements not drawn, the efrag pool is full\n", room.name, (long)room.waiting);
}

/* MWSCRIPT-WATER-LEVEL-STATIC-67 (v0.0.68): the room world's water plane moved from OLD_Z to NEW_Z (aw_water.c
 * AW_WaterPlaneSet, through aw_water_relink). A placement is drawn from the leaves its box was linked into, and the
 * plane parts the room world's air leaf from its water leaf: a placement whose drawn box the plane passed (its side
 * changed: wholly above, cut by it, wholly under) is linked again, so it is drawn on its right side of the surface; the
 * rest keep their efrags (a crank's rise passes a few of a room's placements a frame). A placement waiting for the
 * efrag pool stays waiting (ChimRoom_Link counts it), a taken or disabled one stays out (ChimRoom_Hide). The server's
 * collision never uses the leaves. Nothing while no room is linked in the client's map. */
static int WaterSide (const chim_place_t *p, float z)
{
	if (p->mins[2] >= z)
		return 1;
	if (p->maxs[2] <= z)
		return -1;
	return 0;
}

static void ChimRoom_WaterMoved (float old_z, float new_z)
{
	int i;
	if (!room.on || !room.link_world || room.link_world != cl.worldmodel)
		return;
	room.water_moves++;
	for (i=0 ; i<room.count ; i++)
	{
		chim_place_t *p = &room.places[i];
		if (!p->linked || !p->ent.efrag || WaterSide (p, old_z) == WaterSide (p, new_z))
			continue;
		R_RemoveEfrags (&p->ent);
		room.efrags -= p->leaves;
		room.linked--;
		LinkOne (p);
		room.water_relinked++;
	}
}

void (*aw_water_relink)(float old_z, float new_z) = ChimRoom_WaterMoved;

/* The placements the water plane's moves linked again in the loaded room (0 with no room). */
long ChimRoom_WaterRelinked (void)
{
	return room.on ? room.water_relinked : 0;
}

/* Server side (world.c SV_Move through aw_chim_clip): every placement whose
 * drawn box the move's box meets. */
void ChimRoom_Clip (vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, trace_t *best)
{
	vec3_t low, high;
	int i, k;
	if (!room.on)
		return;
	for (k=0 ; k<3 ; k++)
	{
		low[k] = (start[k] < end[k] ? start[k] : end[k]) + mins[k] - 1;
		high[k] = (start[k] > end[k] ? start[k] : end[k]) + maxs[k] + 1;
		if (low[k] > room.maxs[k] || high[k] < room.mins[k])
			return;
	}
	for (i=0 ; i<room.count ; i++)
	{
		chim_place_t *p = &room.places[i];
		if (!p->linked)
			continue;
		for (k=0 ; k<3 ; k++)
			if (low[k] > p->maxs[k] || high[k] < p->mins[k])
				break;
		if (k != 3)
			continue;
		ChimChunks_ClipPlace (p, room.rot + 9*i, start, mins, maxs, end, best);
		if (best->allsolid)
			return;
	}
}

/* TREES-DEPTH-56 (HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47): the eye's sight, the plant's aim (aw_scenery.c aw_sight,
 * set by aw_scene.c's harvest wrappers; aw_scenery.c AW_SceneryClip calls this in place of chim_world.c's Clip while it
 * is set). A solid sprite tree is a picture the client draws (in no trace) over a placement of a model with no faces,
 * its trunk and roots kept for walking; that placement stopped the view ray of aw_harvest_runtime.c target() before the
 * mushroom or fungus beside the tree, so the plant could not be picked. The sight clips what ChimChunks_Clip (a frame)
 * and ChimRoom_Clip (a room) clip, in the same order, less the placements of such flora collision: a model with no
 * faces whose index name is flora by the builder's own rule (tools/chim/frame_map.py flora_wall_model: under f/, a name
 * starting "flora", or marked "#collision_only"). A drawn model of any name, and a model with no faces of any other
 * name (a room's collision-only wall tile, the Solstheim ring with no faces), still stop it; the world, the edicts (doors,
 * the frame maps' wall boxes) and the authored barriers are not touched here. Each model id's verdict is read from the
 * index's name once and kept until the map ends (ChimRoom_End), in SIGHT_SLOTS slots by id. */
#define SIGHT_SLOTS		64
#define SIGHT_NAME		160
static struct {unsigned id; signed char pass;} sight_seen[SIGHT_SLOTS];	/* pass: 0 not read, 1 passes, -1 stops */
static unsigned long	sight_reads;		/* names read from the index (a test counts them) */

/* 1 when NAME, a model's index name, is flora by the builder's rule (tools/chim/frame_map.py flora_wall_model) */
int ChimRoom_SightFlora (const char *name);
int ChimRoom_SightFlora (const char *name)
{
	char low[SIGHT_NAME];
	const char *stem;
	int k;
	for (k=0 ; name[k] && k < SIGHT_NAME-1 ; k++)
		low[k] = name[k] >= 'A' && name[k] <= 'Z' ? (char)(name[k] + 32) : name[k] == '\\' ? '/' : name[k];
	low[k] = 0;
	stem = strrchr (low, '/');
	stem = stem ? stem + 1 : low;
	return !strncmp (low, "f/", 2) || !strncmp (stem, "flora", 5) || strstr (low, "#collision_only") != NULL;
}

/* Model ID's name from the store's index (as ChimChunks_Pick reads one) into NAME (SIZE bytes): 1 read; 0 not; -1 the
 * index not opened (an id past its models, or no index) */
static int IndexName (unsigned id, char *name, int size)
{
	chim_pack_t index;
	unsigned char row[CHIM_MODEL_DIR_BYTES];
	int ok = 0;
	name[0] = 0;
	if (id >= chim_world.models || !Chim_PackOpen (&index, "world.cwi"))
		return -1;
	if (Chim_PackRead (&index, chim_world.toc.models_at + (long)id*CHIM_MODEL_DIR_BYTES, row, sizeof(row)))
	{
		unsigned at = ChimFormat_U32 (row+16);
		long left = index.bytes - (long)chim_world.toc.names_at - (long)at;
		int n = left < (long)size ? (int)left : size;
		if (n > 1 && Chim_PackRead (&index, chim_world.toc.names_at + (long)at, name, n))
		{
			name[n-1] = 0;
			ok = 1;
		}
	}
	Chim_PackClose (&index);
	return ok;
}

/* Model ID's name for the sight (IndexName, counted); 0 when it cannot be read */
static int SightName (unsigned id, char *name)
{
	int ok = IndexName (id, name, SIGHT_NAME);
	if (ok < 0)
		return 0;
	sight_reads++;
	return ok;
}

/* 1 when the sight passes placement P: its model has no faces and a flora name */
static int SightPasses (const chim_place_t *p)
{
	char name[SIGHT_NAME];
	int slot = (int)(p->model % SIGHT_SLOTS);
	if (!p->ent.model || p->ent.model->nummodelsurfaces > 0)
		return 0;
	if (!sight_seen[slot].pass || sight_seen[slot].id != p->model)
	{
		sight_seen[slot].id = p->model;
		sight_seen[slot].pass = SightName (p->model, name) && ChimRoom_SightFlora (name) ? 1 : -1;
	}
	return sight_seen[slot].pass > 0;
}

/* TREE-VIEW-FLOAT-38: is a placed model ground at a marked flora card's foot? r_main.c R_NeedsFloraLand asks through
 * r_flora_ground (bound in aw_debug.c) about each placed brush model whose box meets a visible marked card's base, once
 * per entity: 1 when its model's index name is flora by the builder's rule (ChimRoom_SightFlora: a rock or a plant
 * under f/, a name starting "flora"; the builder marks a card for the push only for the other names, the walls), 0 any
 * other name or a name that cannot be read, -1 a model that is not a CHIM placement's, or not read yet: at most
 * GROUND_READS names a frame are read from the index (each opens world.cwi, as SightName does), the rest wait for a
 * later frame. Each model id's verdict is kept until the map ends (SightForget), in GROUND_SLOTS slots by id. */
#define GROUND_SLOTS	64
#define GROUND_READS	2
static struct {unsigned id; signed char ground;} ground_seen[GROUND_SLOTS];	/* ground: 0 not read, 1 yes, -1 no */
static int	ground_frame = -0x7fffffff, ground_left;

int ChimRoom_FloraGround (entity_t *ent, int frame);
int ChimRoom_FloraGround (entity_t *ent, int frame)
{
	char name[SIGHT_NAME];
	const model_t *m = ent ? ent->model : NULL;
	unsigned id;
	int slot;
	/* chim_models.c Begin names every placed model's block "chim:m<id>", its model_t first */
	if (!m || m->type != mod_brush || strncmp (m->name, "chim:m", 6))
		return -1;
	id = ((const chim_model_t *)m)->id;
	slot = (int)(id % GROUND_SLOTS);
	if (!ground_seen[slot].ground || ground_seen[slot].id != id)
	{
		if (frame != ground_frame)
		{
			ground_frame = frame;
			ground_left = GROUND_READS;
		}
		if (ground_left <= 0)
			return -1;
		ground_left--;
		ground_seen[slot].id = id;
		ground_seen[slot].ground = SightName (id, name) && ChimRoom_SightFlora (name) ? 1 : -1;
	}
	return ground_seen[slot].ground > 0;
}

/* the names read so far, and a fresh start: chim_world.c MapEnd ends every map through ChimRoom_End, and a model id
 * names another model in another store */
unsigned long ChimRoom_SightReads (void);
unsigned long ChimRoom_SightReads (void)
{
	return sight_reads;
}

static void SightForget (void)
{
	memset (sight_seen, 0, sizeof(sight_seen));
	memset (ground_seen, 0, sizeof(ground_seen));
}

static void SightClip (vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, trace_t *best)
{
	vec3_t low, high;
	int i, j, k;
	for (k=0 ; k<3 ; k++)
	{
		low[k] = (start[k] < end[k] ? start[k] : end[k]) + mins[k] - 1;
		high[k] = (start[k] > end[k] ? start[k] : end[k]) + maxs[k] + 1;
	}
	if (Chim_Active ())
	{
		/* ChimChunks_Clip's loop */
		for (i=0 ; i<chim_frame.count ; i++)
		{
			chim_entry_t *e = &chim_frame.entries[i];
			chim_chunk_t *c;
			if (e->state != CHIM_STATE_ACTIVE)
				continue;
			c = e->chunk.data;
			for (k=0 ; k<3 ; k++)
				if (low[k] > c->maxs[k] || high[k] < c->mins[k])
					break;
			if (k != 3)
				continue;
			for (j=0 ; j<c->records ; j++)
			{
				chim_place_t *p = &c->places[j];
				if (!p->linked)
					continue;
				for (k=0 ; k<3 ; k++)
					if (low[k] > p->maxs[k] || high[k] < p->mins[k])
						break;
				if (k != 3 || SightPasses (p))
					continue;
				ChimChunks_ClipPlace (p, c->rot ? c->rot + 9*j : NULL, start, mins, maxs, end, best);
				if (best->allsolid)
					return;
			}
		}
		return;
	}
	/* ChimRoom_Clip's loop */
	if (!room.on)
		return;
	for (k=0 ; k<3 ; k++)
		if (low[k] > room.maxs[k] || high[k] < room.mins[k])
			return;
	for (i=0 ; i<room.count ; i++)
	{
		chim_place_t *p = &room.places[i];
		if (!p->linked)
			continue;
		for (k=0 ; k<3 ; k++)
			if (low[k] > p->maxs[k] || high[k] < p->mins[k])
				break;
		if (k != 3 || SightPasses (p))
			continue;
		ChimChunks_ClipPlace (p, room.rot + 9*i, start, mins, maxs, end, best);
		if (best->allsolid)
			return;
	}
}

/* aw_scenery.c's (declared there, not in a header a CHIM stage keys) */
void (*aw_chim_sight_clip)(vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, trace_t *best) = SightClip;

/* PICKUP-PLACED-58: the placements of one original reference (every cut piece
 * of it: the record's reference less the piece bits, tools/chim/cut.py) leave
 * the room (HIDE 1: not drawn, not solid; their efrags go now) or come back
 * (HIDE 0: an Enable). The record stays; the next map loads it whole again and
 * the object state hides it again (aw_mwhost.c). Returns the placements changed. */
#define ROOM_SOURCE_MASK	0xFFFFFFu
/* REF-IDENTITY-MERGED-MASTER-66, the engine side: placement I is of
 * REFERENCE when its source number (the record's reference less the piece
 * bits) is REFERENCE, or when REFERENCE is that number's stable reference id.
 * The room record carries the merged master's number (master index x 2^22 +
 * the reference's own number, tools/chim/cut.py source_ref); the use table,
 * the object state and the saved games name a reference by its stable id
 * (master index x 2^20 + number, tools/ref_identity.py stable_ref); the
 * scripts by the merged number. The base game's numbers (below 2^20) are both
 * forms at once; an expansion's merged number (from 2^22) and stable id
 * (2^20 up to 3 x 2^20) never meet a base number or each other, so either form
 * finds the placement (the expansions' rooms: their items, taking, hiding and
 * the containers' aim). */
static int RoomRefIs (int i, unsigned reference)
{
	unsigned n = ChimFormat_U32 (room.records + (long)i*CHIM_RECORD_BYTES_PLACED + 4) & ROOM_SOURCE_MASK;
	return n == reference || (n >= (1u << 22) && (((n >> 22) << 20) | (n & 0x3FFFFFu)) == reference);
}

/* MWSCRIPT-ROTATE-NO-ENTITY-59, the outdoor half (v0.0.70): a script names a placement of the loaded frame that no M
 * row of the door table lists (aw_hinged_door.c AW_MoverAdopt, AW_PlacementTouches; OpenMW 0.53 moves and turns any
 * reference of the active cells: mwscript/transformationextensions.cpp OpRotate, OpMove, OpSetPos, OpSetAtStart,
 * mwworld/worldimp.cpp rotateObject): the swinging signs and lanterns of script SignRotate (377 placements outdoors),
 * the bobbing crates of Float (66), the Holamayan cover. A chunk keeps no reference after its load (chim_chunks.c
 * LoadCatalogue reads each record's and gives it only to the door hook), so the placement is looked for where the
 * script's object stands (NEAR, its attach origin, map units; a named object has none and stays a door-table row's
 * work): an owned record of a loaded chunk within FRAME_ADOPT_NEAR units of it across (x and y), confirmed by its own
 * record read again from its sector (its reference, as RoomRefIs compares one; one 48-byte read, as dbg hud pin reads
 * one, ChimChunks_Pick), at most FRAME_ADOPT_READS of them. Every loaded copy of it then carries CHIM_PLACE_HINGED, so
 * the movers' hooks take it by its pid (ChimMovers_Turn, ChimMovers_Shift, ChimMovers_Origin, ChimChunks_DoorClip; it
 * is drawn and solid as before, its box grows when it first turns); a chunk loaded later takes it through the door
 * table's row (the frames' door hook) or, for a touch test, the next call here, with no read. What a search found or
 * missed is kept (FRAME_REFS, the most recent): a found one for its map, a miss until a chunk has loaded since. At most
 * FRAME_ADOPT_SEARCHES searches a frame (a town's signs are taken over a few frames; the rest wait, counted). Cost: a
 * look at the kept rows a call; a search one pass over the loaded chunks' squares and the owned records of the one or
 * two that hold NEAR. 64 x 20 = 1,280 bytes. */
#define FRAME_REFS				64
#define FRAME_ADOPT_NEAR		16.f
#define FRAME_ADOPT_SQUARE		128.f		/* a chunk's own square, widened: an origin at its border */
#define FRAME_ADOPT_SEARCHES	4
#define FRAME_ADOPT_READS		4
static struct {unsigned reference, pid; int found; unsigned long loads, map;} frame_refs[FRAME_REFS];
static int frame_refs_next, frame_searches_now, frame_searches_tick;
static unsigned long frame_refs_searched, frame_refs_adopted, frame_refs_read, frame_refs_waited;

/* Every loaded copy of PID carries CHIM_PLACE_HINGED (the index made again when one did not): the copies */
static int FrameMark (unsigned pid)
{
	int i, j, n = 0;
	for (i=0 ; i<chim_frame.count ; i++)
	{
		chim_entry_t *e = &chim_frame.entries[i];
		chim_chunk_t *c = e->chunk.data;
		if (e->state == CHIM_STATE_ABSENT || !c)
			continue;
		for (j=0 ; j<c->records ; j++)
			if (c->places[j].pid == pid)
			{
				if (!(c->places[j].flags & CHIM_PLACE_HINGED))
				{
					c->places[j].flags |= CHIM_PLACE_HINGED;
					frame_copies_ok = 0;
				}
				n++;
			}
	}
	return n;
}

/* the reference of owned record J (placement PID) of chunk ENTRY, read again from its sector: 1 and *REF */
static int FrameRecordRef (int entry, int j, unsigned pid, unsigned *ref)
{
	const chim_entry_t *e = &chim_frame.entries[entry];
	const chim_chunk_t *c = e->chunk.data;
	unsigned char raw[CHIM_RECORD_BYTES];
	chim_record_t r;
	chim_pack_t *pack;
	long at = (long)j*(c->rot ? CHIM_RECORD_BYTES_PLACED : ChimFormat_RecordBytes (chim_world.minor));
	frame_refs_read++;
	if (j >= c->owned || !(pack = Chim_File (e->file)) ||
		!Chim_PackRead (pack, e->disk.offset + CHIM_CHUNK_HEAD_BYTES + at, raw, CHIM_RECORD_BYTES) ||
		!ChimFormat_Record (raw, &r) || r.pid != pid)
		return 0;
	*ref = r.ref;
	return 1;
}

static int ChimFrame_Adopt (unsigned reference, const float *near, unsigned *pid)
{
	int i, j, k, reads = 0, found = 0;
	unsigned ref, n, at_pid = 0;
	if (!reference || !near || !chim_frame.count || !chim_frame.entries)
		return 0;
	for (k=0 ; k<FRAME_REFS ; k++)
		if (frame_refs[k].map == frame_maps && frame_refs[k].reference == reference && frame_refs[k].loads)
			break;
	if (k < FRAME_REFS && frame_refs[k].found)
	{
		/* the copies loaded since take the movers' hooks too (a mover's through its row already) */
		if (frame_refs[k].loads != chim_world.chunk_loads + 1)
		{
			FrameMark (frame_refs[k].pid);
			frame_refs[k].loads = chim_world.chunk_loads + 1;
		}
		*pid = frame_refs[k].pid;
		return 1;
	}
	if (k < FRAME_REFS && frame_refs[k].loads == chim_world.chunk_loads + 1)
		return 0;		/* missed, and no chunk has loaded since */
	if (frame_searches_tick != host_framecount)
	{
		frame_searches_tick = host_framecount;
		frame_searches_now = 0;
	}
	if (frame_searches_now >= FRAME_ADOPT_SEARCHES)
	{
		frame_refs_waited++;	/* the next frame looks */
		return 0;
	}
	frame_searches_now++;
	frame_refs_searched++;
	for (i=0 ; i<chim_frame.count && !found && reads < FRAME_ADOPT_READS ; i++)
	{
		chim_entry_t *e = &chim_frame.entries[i];
		chim_chunk_t *c = e->chunk.data;
		if (e->state == CHIM_STATE_ABSENT || !c ||
			near[0] < e->low[0] - FRAME_ADOPT_SQUARE || near[0] > e->high[0] + FRAME_ADOPT_SQUARE ||
			near[1] < e->low[1] - FRAME_ADOPT_SQUARE || near[1] > e->high[1] + FRAME_ADOPT_SQUARE)
			continue;
		for (j=0 ; j<c->owned && reads < FRAME_ADOPT_READS ; j++)
		{
			float dx = c->places[j].ent.origin[0] - near[0], dy = c->places[j].ent.origin[1] - near[1];
			if (dx*dx + dy*dy > FRAME_ADOPT_NEAR*FRAME_ADOPT_NEAR)
				continue;
			reads++;
			if (!FrameRecordRef (i, j, c->places[j].pid, &ref))
				continue;
			n = ref & ROOM_SOURCE_MASK;
			if (n == reference || (n >= (1u << 22) && (((n >> 22) << 20) | (n & 0x3FFFFFu)) == reference))
			{
				at_pid = c->places[j].pid;
				found = 1;
				break;
			}
		}
	}
	if (k == FRAME_REFS)
	{
		k = frame_refs_next;
		frame_refs_next = (frame_refs_next + 1) % FRAME_REFS;
	}
	frame_refs[k].reference = reference;
	frame_refs[k].map = frame_maps;
	frame_refs[k].loads = chim_world.chunk_loads + 1;		/* 0: an empty row */
	frame_refs[k].found = found;
	frame_refs[k].pid = at_pid;
	if (!found)
		return 0;
	FrameMark (at_pid);
	frame_refs_adopted++;
	*pid = at_pid;
	return 1;
}

/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76 (aw_inspect.h aw_chim_place_find): dbg goto ref and dbg tp id ref reached only
 * the references of the id table (tp-ids.lut), which holds every placed kind but statics, so a tree, a rock or a wall
 * of the map in play was "no placement" (florasweep76's Solstheim trees: references 2098595 on sl0104, 2103888 on
 * sl0079). The loaded map's own placements answer: the room's from its resident record (each placement's reference at
 * +4, RoomRefIs), every piece of it in its box; a frame's from its chunks' sectors, the chunks of every frame of a
 * window, loaded or not (a chunk keeps no reference after its load, LoadCatalogue), each chunk's head and then its
 * owned records FIND_BLOCK at a time into the stack (920 bytes), never its reach copies (each is another chunk's owned
 * record). A record is of the reference when their stable ids are the same (FindStable: a cut piece's bits dropped, a
 * merged master's number taken to its stable id; tools/chim/cut.py, tools/ref_identity.py). The frame placement found
 * last is kept in its frame's own units (find_kept: its frame cell, its map), so the command's later asks (the measure,
 * the teleport's arrival) read nothing again while that frame is loaded. Nothing else stays; nothing runs a frame. */
#define FIND_BLOCK		16
static struct {int valid; unsigned reference; unsigned long map; int cx, cy; aw_chim_found_t at;} find_kept;
static unsigned long	find_searches, find_reads;		/* frame searches made, reads made by them (chim status) */

static unsigned FindStable (unsigned n)
{
	n &= ROOM_SOURCE_MASK;
	return n >= (1u << 22) ? (((n >> 22) << 20) | (n & 0x3FFFFFu)) : n;
}

/* the model's name of OUT (sanitised as dbg hud pin's) */
static void FindName (aw_chim_found_t *out)
{
	int k;
	if (IndexName (out->model, out->name, (int)sizeof(out->name)) <= 0)
		out->name[0] = 0;
	for (k=0 ; out->name[k] ; k++)
		if ((unsigned char)out->name[k] < 32 || (unsigned char)out->name[k] > 126)
			out->name[k] = '?';
}

/* the loaded room's placements of stable id WANT: the first one's point, every one's box */
static int RoomFind (unsigned want, aw_chim_found_t *out)
{
	int i, k, found = 0;
	for (i=0 ; i<room.count ; i++)
	{
		const chim_place_t *p = &room.places[i];
		unsigned ref = ChimFormat_U32 (room.records + (long)i*CHIM_RECORD_BYTES_PLACED + 4);
		if (FindStable (ref) != want)
			continue;
		if (!found++)
		{
			out->pid = p->pid;
			out->ref = ref;
			out->model = p->model;
			VectorCopy (p->ent.origin, out->origin);
			VectorCopy (p->mins, out->mins);
			VectorCopy (p->maxs, out->maxs);
			continue;
		}
		for (k=0 ; k<3 ; k++)
		{
			if (p->mins[k] < out->mins[k])
				out->mins[k] = p->mins[k];
			if (p->maxs[k] > out->maxs[k])
				out->maxs[k] = p->maxs[k];
		}
	}
	return found > 0;
}

/* the frames' slots to look through: slot S's entries [*FIRST, *FIRST + *COUNT), its frame cell and its offset (frame-local
 * to the session's units); 0 when S holds no frame */
static int FindSlot (int s, int *first, int *count, int *cx, int *cy, float *dx, float *dy)
{
	if (!chim_frame.window)
	{
		if (s)
			return 0;
		*first = 0;
		*count = chim_frame.count;
		*cx = chim_frame.frame.cx;
		*cy = chim_frame.frame.cy;
		*dx = *dy = 0;
		return 1;
	}
	if (s >= CHIM_WINDOW_SLOTS || !chim_frame.slot[s].used)
		return 0;
	*first = chim_frame.slot[s].base;
	*count = chim_frame.slot[s].count;
	*cx = chim_frame.slot[s].cx;
	*cy = chim_frame.slot[s].cy;
	*dx = chim_frame.slot[s].offset[0];
	*dy = chim_frame.slot[s].offset[1];
	return 1;
}

/* the loaded frames' owned records of stable id WANT, read from their sectors: the first one, in its frame's own units
 * (*CX, *CY its frame cell, D its offset to the session's units) */
static int FrameFind (unsigned want, aw_chim_found_t *out, int *cx, int *cy, float *d)
{
	unsigned char raw[CHIM_CHUNK_HEAD_BYTES + FIND_BLOCK*CHIM_RECORD_BYTES_PLACED];
	int s, i, j, k, m, first, count, rb, take;
	for (s=0 ; s<CHIM_WINDOW_SLOTS ; s++)
	{
		if (!FindSlot (s, &first, &count, cx, cy, &d[0], &d[1]))
			continue;
		for (i=first ; i<first + count && i<chim_frame.count ; i++)
		{
			const chim_entry_t *e = &chim_frame.entries[i];
			chim_chunk_head_t head;
			chim_pack_t *pack;
			if (e->disk.owned <= 0)
				continue;
			out->chunks++;
			out->reads++;
			find_reads++;
			if (!(pack = Chim_File (e->file)) || !Chim_PackRead (pack, e->disk.offset, raw, CHIM_CHUNK_HEAD_BYTES) ||
				!ChimFormat_ChunkHead (raw, &head) || head.owned != e->disk.owned)
				continue;		/* unreadable: the next chunk */
			rb = ChimFormat_RecordBytes (chim_world.minor);
			if (chim_world.minor >= CHIM_TERC_MINOR)
			{
				/* 0.10: the head says its record size (LoadCatalogue) */
				if (head.record_bytes != 0 && head.record_bytes != CHIM_RECORD_BYTES_PLACED)
					continue;
				rb = head.record_bytes == CHIM_RECORD_BYTES_PLACED ? CHIM_RECORD_BYTES_PLACED : CHIM_RECORD_BYTES;
			}
			for (j=0 ; j<head.owned ; j+=take)
			{
				take = head.owned - j < FIND_BLOCK ? head.owned - j : FIND_BLOCK;
				out->reads++;
				find_reads++;
				if (!(pack = Chim_File (e->file)) ||
					!Chim_PackRead (pack, e->disk.offset + CHIM_CHUNK_HEAD_BYTES + (long)j*rb, raw, (long)take*rb))
					break;
				for (k=0 ; k<take ; k++)
				{
					chim_record_t r;
					if (!ChimFormat_Record (raw + k*rb, &r) || FindStable (r.ref) != want)
						continue;
					out->pid = r.pid;
					out->ref = r.ref;
					out->model = r.model;
					VectorCopy (r.origin, out->origin);
					for (m=0 ; m<3 ; m++)
					{
						out->mins[m] = r.mins[m];
						out->maxs[m] = r.maxs[m];
					}
					return 1;
				}
			}
		}
	}
	return 0;
}

/* OUT (frame-local) into the session's units: its frame's offset D */
static void FindShift (aw_chim_found_t *out, const float *d)
{
	int k;
	for (k=0 ; k<2 ; k++)
	{
		out->origin[k] += d[k];
		out->mins[k] += d[k];
		out->maxs[k] += d[k];
	}
}

/* the frame placement kept by the last search into the session's units now: its frame's slot offset; 0 when that
 * frame is no longer loaded (or the map is another) */
static int FindKept (unsigned want, aw_chim_found_t *out)
{
	int s, first, count, cx, cy;
	float d[2];
	if (!find_kept.valid || find_kept.reference != want || find_kept.map != frame_maps)
		return 0;
	for (s=0 ; s<CHIM_WINDOW_SLOTS ; s++)
		if (FindSlot (s, &first, &count, &cx, &cy, &d[0], &d[1]) && cx == find_kept.cx && cy == find_kept.cy)
		{
			*out = find_kept.at;
			FindShift (out, d);
			out->kept = 1;
			out->chunks = out->reads = 0;
			return 1;
		}
	return 0;
}

static int ChimPlace_Find (unsigned reference, aw_chim_found_t *out)
{
	unsigned want = FindStable (reference);
	int cx = 0, cy = 0;
	float d[2] = {0, 0};
	memset (out, 0, sizeof(*out));
	if (!want)
		return 0;
	if (room.on)
	{
		out->searched = out->room = 1;
		if (!RoomFind (want, out))
			return 0;
		FindName (out);
		return 1;
	}
	if (!chim_frame.count || !chim_frame.entries)
		return 0;
	out->searched = 1;
	if (FindKept (want, out))
		return 1;
	find_searches++;
	find_kept.valid = 0;
	if (!FrameFind (want, out, &cx, &cy, d))
		return 0;
	FindName (out);
	find_kept.valid = 1;
	find_kept.reference = want;
	find_kept.map = frame_maps;
	find_kept.cx = cx;
	find_kept.cy = cy;
	find_kept.at = *out;
	FindShift (out, d);
	return 1;
}
int (*aw_chim_place_find)(unsigned reference, aw_chim_found_t *out) = ChimPlace_Find;

/* The loaded room's drawn placements of REFERENCE (0: the room does not draw
 * it). Read once per map by the focus table (aw_inventory.c focus_load). */
int ChimRoom_Has (unsigned reference)
{
	int i, found = 0;
	if (!room.on || !reference)
		return 0;
	for (i=0 ; i<room.count ; i++)
		if (room.places[i].linked && RoomRefIs (i, reference))
			found++;
	return found;
}
/* ROOM-OBJECTS-MISSING-62: where the view ray from EYE along the unit vector DIR first enters the drawn box of a
 * linked placement of REFERENCE (map units along the ray), -1 when it misses them all or the room is off. A
 * container is aimed at by its box, as a placed item by its model (PLACED-PIT-AXE-NO-FOCUS-61). Called through
 * aw_placed.c's room ray hook, which declares it there. */
float ChimRoom_RayRef (unsigned reference, const float *eye, const float *dir);
float ChimRoom_RayRef (unsigned reference, const float *eye, const float *dir)
{
	int i;
	float best = -1, lo, hi;
	if (!room.on || !reference)
		return -1;
	for (i=0 ; i<room.count ; i++)
	{
		chim_place_t *p = &room.places[i];
		if (!p->linked || !RoomRefIs (i, reference))
			continue;
		if (AW_RayBox (eye, dir, p->mins, p->maxs, &lo, &hi) && (best < 0 || lo < best))
			best = lo;
	}
	return best;
}
/* MIST-STATIC-WHITE-SCREEN-79 (aw_efx_world.c, which declares it): the light level of the loaded room's placement of
 * REFERENCE (1 to 255, the room's ambient and lights at it: tools/chim/interior.py), 0 for none, no level or no room. */
int ChimRoom_RefLight (unsigned reference);
int ChimRoom_RefLight (unsigned reference)
{
	int i;
	if (!room.on || !reference)
		return 0;
	for (i=0 ; i<room.count ; i++)
		if (RoomRefIs (i, reference))
			return room.places[i].ent.aw_light;
	return 0;
}
/* MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68 (aw_objpose.c): a placement whose group's end pose draws nothing is out of the
 * room (ROOM_POSE_HIDDEN) apart from a script's Disable (ROOM_DISABLED): an Enable does not bring back a placement its
 * pose hides, a pose that draws again does not bring back a disabled one. Run-time bits above the record's flags and
 * the movers' (CHIM_PLACE_HINGED, CHIM_PLACE_TURNED). */
#define ROOM_POSE_HIDDEN	0x100000
#define ROOM_DISABLED		0x200000

int ChimRoom_Hide (unsigned reference, int hide)
{
	int i, changed = 0;
	if (!room.on || !reference)
		return 0;
	for (i=0 ; i<room.count ; i++)
	{
		chim_place_t *p = &room.places[i];
		if (!RoomRefIs (i, reference))
			continue;
		if (hide)
			p->flags |= ROOM_DISABLED;
		else
			p->flags &= ~ROOM_DISABLED;
		if (p->linked == !hide || (!hide && (p->flags & ROOM_POSE_HIDDEN)))
			continue;
		if (hide)
		{
			if (p->ent.efrag)
				R_RemoveEfrags (&p->ent);
			p->ent.efrag = NULL;
			p->linked = 0;
		}
		else
		{
			p->linked = 1;
			if (room.link_world && room.link_world == cl.worldmodel)
				LinkOne (p);
		}
		changed++;
	}
	return changed;
}

/* MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68: the loaded room's record name into NAME and its load serial (a new load, also of
 * the same room, has another): 1, 0 with no room (aw_objpose.c applies a room's saved poses once per load) */
int ChimRoom_Loaded (char *name, int size, unsigned long *serial);
int ChimRoom_Loaded (char *name, int size, unsigned long *serial)
{
	if (!room.on)
		return 0;
	if (name && size > 0)
	{
		strncpy (name, room.name, size-1);
		name[size-1] = 0;
	}
	if (serial)
		*serial = room_loads;
	return 1;
}

/* MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68 (aw_objpose.c, the end pose of a script's animation group): every placement of
 * REFERENCE in the loaded room takes the store model MODEL, which the record lists (the room conversion adds the
 * end-pose models to it: tools/chim/anim_poses.py), with its drawn box BOX (mins, maxs, the record's stored form); the
 * model is the block's first member, so its drawing and its collision (ChimChunks_ClipPlace: the model's piece table or
 * hull, turned by the placement's matrix, which stays) change together. MODEL -1: the end pose draws nothing, the
 * placement leaves the room until a pose that draws (ROOM_POSE_HIDDEN). A placement linked into the client's world is
 * linked again at its new box. Returns the placements changed (0: none of REFERENCE, or a model the record does not
 * list: left as it is). */
int ChimRoom_PoseModel (unsigned reference, int model, const short *box);
int ChimRoom_PoseModel (unsigned reference, int model, const short *box)
{
	int i, j, k, changed = 0;
	if (!room.on || !reference)
		return 0;
	for (i=0 ; i<room.count ; i++)
	{
		chim_place_t *p = &room.places[i];
		if (!RoomRefIs (i, reference))
			continue;
		if (model < 0)
		{
			p->flags |= ROOM_POSE_HIDDEN;
			if (p->linked)
			{
				if (p->ent.efrag)
					R_RemoveEfrags (&p->ent);
				p->ent.efrag = NULL;
				p->linked = 0;
			}
			changed++;
			continue;
		}
		for (j=0 ; j<room.models && room.model[j]->id != (unsigned)model ; j++)
			;
		if (j == room.models || !box)
			continue;
		if (p->linked && p->ent.efrag)
		{
			R_RemoveEfrags (&p->ent);
			p->ent.efrag = NULL;
			room.efrags -= p->leaves;
			room.linked--;
		}
		p->model = (unsigned)model;
		p->ent.model = &room.model[j]->model;
		for (k=0 ; k<3 ; k++)
		{
			p->mins[k] = box[k];
			p->maxs[k] = box[3+k];
			if (p->mins[k] < room.mins[k]) room.mins[k] = p->mins[k];
			if (p->maxs[k] > room.maxs[k]) room.maxs[k] = p->maxs[k];
		}
		p->flags &= ~ROOM_POSE_HIDDEN;
		if (!p->linked && !(p->flags & ROOM_DISABLED))
			p->linked = 1;
		if (p->linked && room.link_world && room.link_world == cl.worldmodel)
			LinkOne (p);
		changed++;
	}
	return changed;
}

void ChimRoom_Report (void)
{
	/* MWSCRIPT-ROTATE-NO-ENTITY-59: the frames' movers (since the start; the index now) */
	if (!room.on && (frame_refs_searched || frame_index_made))
		Con_Printf ("frame movers: %lu copies indexed now (%s), the index made %lu times for %lu looks (%lu passes over every "
			"loaded placement); scripts named %lu placements no table lists (searched), %lu taken by the movers' hooks, %lu "
			"records read again, %lu waited a frame\n", (unsigned long)frame_copy_count,
			frame_copies_over ? "full: the loaded placements are searched" : "every one", frame_index_made,
			frame_index_looks, frame_index_searches, frame_refs_searched, frame_refs_adopted, frame_refs_read,
			frame_refs_waited);
	/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: the debug commands' searches of the frames' records (since the start) */
	if (find_searches)
		Con_Printf ("frame reference searches (dbg goto ref, dbg tp id ref): %lu, %lu reads of the chunks' sectors\n",
			find_searches, find_reads);
	if (!room.on)
		return;
	Con_Printf ("room: %s, %ld placements (%ld linked, %ld efrags, %ld waiting, %ld hinged doors), %ld models %ld KiB, record %ld bytes, loaded in %ld ms\n",
		room.name, (long)room.count, (long)room.linked, (long)room.efrags, (long)room.waiting, (long)room.doors,
		(long)room.models, room.model_bytes/1024, room.bytes, (long)(room.seconds*1000));
	if (room_grown)
		Con_Printf ("room: loaded whole on try %d; it grew %d time%s, each after a request the full zone refused (counted as failed, then loaded again)\n",
			room_tries, room_grown, room_grown == 1 ? "" : "s");
	if (room.water_moves)
		Con_Printf ("room: the water plane moved %ld times; %ld placements it passed were linked again\n",
			room.water_moves, room.water_relinked);
	if (room_refs_searched)
		Con_Printf ("room: scripts named %lu placements no table lists (searched since the start); %lu taken by the movers' hooks\n",
			room_refs_searched, room_refs_adopted);
}
