/* SPDX-License-Identifier: GPL-2.0-or-later
 * CHIM world: start-up probe, per-map activation, memory banks, the hooks
 * into the legacy engine and the "chim" console command.
 *
 * Memory (docs/WORLD_STREAMER.md, "Memory placement"): CHIM never grows the
 * Hunk at run time. A CHIM map takes one bank from the Hunk when it starts
 * (the map budget pays for it, Host_ClearMemory returns it), sized by
 * chim_zone_kib and never closer than chim_reserve_kib to the Hunk's end.
 * "-chimcache <KiB>" adds a bank of extra Fast RAM, allocated once at start-up
 * and only on request, that keeps shared models and textures across map
 * changes. Without it (the 2 MiB Chip + 16 MiB Fast baseline) everything goes
 * with the map, exactly as Quake drops brush models at a map change.
 * Without -chimcache, the same kind of bank is taken automatically at the
 * start (Chim_MemoryStart, after config.cfg): the free Fast RAM beyond a
 * margin for the system, in one bank per memory region (chim_zone.h
 * ChimZone_AutoStep); aw_autoram 0 (Options > Video > Extra RAM) turns it off. The
 * 16 MiB baseline never reaches the first bank and plays exactly as before.
 */
#include "quakedef.h"
#include "aw_links.h"
#include "aw_rcount.h"
#include "chim_local.h"
#include "chim_handles.h"
#include "aw_blockfile.h"
#include "aw_town.h"
#include "aw_mappath.h"
#include "aw_spike.h"
#include "aw_hinged_door.h"
#include "aw_tryalloc.h"
#include "aw_fastrelease.h"
#ifdef AMIGA
#include <proto/exec.h>
#include <exec/memory.h>
#endif

chim_world_t	chim_world;

/* The zone for a CHIM map (v0.0.33-dev1, measured in FS-UAE on Balmora's
 * CHIM frame map): the largest that keeps the 2 MiB Hunk-gap safety at the
 * load peak (peak 9,218,800 of 11,534,336 bytes with 6,656 KiB; 6,864 KiB
 * leaves 2,102,544), rounded down to 16 KiB. tools/engine_limits.py reads
 * these defaults for the builder's CHIM heap gate. */
static cvar_t	chim_zone_kib = {"chim_zone_kib", "6864"};
static cvar_t	chim_reserve_kib = {"chim_reserve_kib", "2048"};
/* When the zone leaves room for what a map used on its last load: 2 always
 * (the first method), 1 only on frame maps that state "_chim_hunk_rest" (the
 * default: a frame map from before the statement keeps its full zone and the
 * gap is said after loading, until its builder states the figure), 0 never. */
static cvar_t	chim_rest_measured = {"chim_rest_measured", "1"};
/* The Vivec Arena Pit's room type (the maintainer, 2026-10-28: one saved setting picks the method; PERF-ARENA-PIT-
 * SLOW-48): -1 (default) = the type its room map names as the default ("_chim_room_type_default", the builder's
 * config/chim-rooms.json), 0 = the bowl whole (the method up to v0.0.54-dev1), 1 = tiles, 2 = tiles + the room detail
 * budget (the default since the maintainer's decision of 2026-10-28). A room map with "_chim_room_types" "0 1 2" holds its default type as rooms/<room>.crm and each other type as
 * rooms/<room>t<N>.crm on the same store; only the chosen record's models load. Read when the room map loads. */
static cvar_t	aw_vivec_arena_pit_type = {"aw_vivec_arena_pit_type", "-1", true};
/* The same setting picks the type of every room with types: Akulakhan's Chamber (rifa4ef181ed) too, 0 = exact
 * standing bevels on every collision plate, 1 = exact on the near-horizontal plates only, 2 = approximate everywhere
 * (AKULAKHAN-CHAMBER-32MB-STALL-53; one setting, the resident registry budget). */
static cvar_t	chim_read_kib = {"chim_read_kib", "32"};
static cvar_t	chim_buffer_kib = {"chim_buffer_kib", "32"};
/* ROOM-FIRST-LOAD-SLOW-67: a file of the index's file table this large or larger (KiB) takes its length from the file
 * system when it opens (its header block: common.c COM_FindFileIn on the Amiga, Lock and Examine), checked against
 * the index's size; the open measures it by a seek to its end only when the two disagree. That seek walks the file's
 * whole extension chain on FFS, one block per 36 KiB: about 1,850 blocks for a 66 MB pack of the interiors store, on
 * every open (23 opens in Akulakhan's Chamber's load on v0.0.72-dev9). -1: every open measures by a seek to the end
 * (the method up to v0.0.72-dev9); 0: every file of the table asks the file system. Small files keep the seek: it
 * walks a block or two, less than a second name lookup. */
static cvar_t	chim_open_examine_kib = {"chim_open_examine_kib", "1024"};
/* ROOM-FIRST-LOAD-SLOW-67: the handles of the index's files a room load may keep open at once (Chim_FilesWiden, at most
 * CHIM_HANDLES_MAX). A room reads its models in the record's order and each model's textures in the middle of its
 * stream, all from a few 64 MiB packs: through CHIM_OPEN_FILES handles, one to a file, every jump back (the stream's
 * next lump after a texture past it, the next model before the last texture) walked the pack's extension blocks from
 * its start on FFS. A read now takes the handle of its file that walks least to it, or one more handle of the file;
 * the extra handles close when the try ends, whatever its outcome (Chim_FilesNarrow). CHIM_OPEN_FILES (4) or less:
 * one handle to a file, the method up to v0.0.72-dev9. */
static cvar_t	chim_room_handles = {"chim_room_handles", "12"};
/* 0: towns use their region maps: LEGACY TOWN REGIONS, the A/B of a historical regression only (an image that ships
 * region maps, an engine built with AW_LEGACY_TOWN_REGIONS 1: aw_town.h, BUILD-LEGACY-ENGINE-PATHS-48) */
static cvar_t	chim_towns = {"chim_towns", "1"};
cvar_t	chim_debug = {"chim_debug", "0"};
/* Ring and frame-world settings (CHIM-ZONE-RING-THRASH-33): the frame-world
 * pool reserved at map start, two slots of chim_pool_kib each (0: taken from
 * the zone at each rebuild, which can find no contiguous room in a full zone;
 * Balmora's largest pool is about 410 KB, a larger one falls back to a
 * per-rebuild allocation), and overrides of the world's draw distance (0: the
 * world's) and prefetch margin (-1: the world's) for measurements. */
cvar_t	chim_pool_kib = {"chim_pool_kib", "384"};
cvar_t	chim_draw_distance = {"chim_draw_distance", "0"};
cvar_t	chim_prefetch = {"chim_prefetch", "-1"};
/* 1: chunks beyond the active ring are prefetched only into free room (no
 * eviction); 0: prefetch may evict like any load (the first CHIM runs). */
cvar_t	chim_prefetch_room = {"chim_prefetch_room", "1"};
/* The frame world (CHIM-REBUILD-COST-33), read at map start: 1 incremental
 * (chunks join and leave the pool, nothing else moves), 0 a full rebuild on
 * every change (the first method). chim_graft_kib: frame-world bytes copied
 * per frame (at least one chunk; chunks within the collision margin never
 * wait; 0: no budget). chim_lookahead: prefetch towards the point this far
 * ahead of the player (-1: the world's prefetch margin; 0: off). */
cvar_t	chim_graft_mode = {"chim_graft_mode", "1"};
/* CHIM-GRAFT-REPACK-EMPTY-33: 1 = a repack without room for the whole ring keeps
 * the nearest chunks that fit its block; 0 = the first method (the block is let
 * go and the ring may come back empty). */
cvar_t	chim_graft_trim = {"chim_graft_trim", "1"};
cvar_t	chim_graft_kib = {"chim_graft_kib", "16"};
cvar_t	chim_lookahead = {"chim_lookahead", "-1"};
/* When the zone is full (CHIM-CHUNK-LOAD-FAIL-33), 0 being the first method
 * of each. chim_release 1: a chunk within the active radius keeps what it
 * has in the zone while it loads the rest (its catalogue, terrain and
 * models are locked during the load); when it finds no room it releases
 * the active chunk farthest from the player, farther than itself and
 * outside the collision margin (past the active radius first), and tries
 * again; a released chunk is not activated again for 50 ticks; a chunk
 * within the collision margin that failed tries again on the next tick.
 * chim_release 2 (the default): the same, but only the farther chunks whose
 * locks make the request fit one run of the zone go, all at once, and none
 * when even all of them would not (chim_chunks.c Release;
 * CHIM-ZONE-RELEASE-FLICKER-42); 1 stays selectable.
 * chim_partial 1: a chunk whose model has no room is activated without it,
 * so its ground and its other placements are there; the model follows when
 * there is room. chim_zone_ends: blocks smaller than this many KiB come
 * from the zone's high end, larger ones first fit from the low end, so small
 * locked blocks (textures, chunk catalogues and terrain) do not split the
 * room large models need (chim_zone.c ChimZone_SetEnds); 0: first fit for
 * every block (the first method). */
cvar_t	chim_zone_ends = {"chim_zone_ends", "64"};
cvar_t	chim_release = {"chim_release", "2"};
cvar_t	chim_partial = {"chim_partial", "1"};
/* CHIM_INDEX_KEEP_PATHS 1 (compile switch, -DCHIM_INDEX_KEEP_PATHS=1): the
 * index keeps every file row's path (the first method, 33 bytes a row); 0
 * (the default): only paths that are not the builder's own name for the row
 * (chim_file_row_t). A compile switch, not a console variable: no resident
 * registry growth (ENGINE-RESIDENT-REGISTRY-GROWTH-36). Defined in chim_local.h. */
/* aw_fog.c: a CHIM map's view distance is limited by its world's data, not
 * by the region table. */
extern int (*aw_chim_view_reach)(void);
/* aw_scene.c: the player passed into another frame's cell; 1 when the
 * crossing streams (type 1, the window holds that frame), with its cell. */
extern int (*aw_chim_cross)(const float *origin, int *cx, int *cy);
extern int (*aw_chim_recentre)(int cx, int cy, const float *d, int apply);
extern cvar_t aw_drawdistance;
int AW_DrawDistance (void);
int AW_OpeningStoryHidden (void);
/* aw_hinged_door.c turns hinged door placements through these (chim.h);
 * defined here so the host tests of the streamer link without it. */
int (*aw_chim_door_yaw)(unsigned pid, float yaw);
int (*aw_chim_door_clip)(unsigned pid, vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, trace_t *trace);
int (*aw_chim_door_model)(unsigned pid, float origin[3], float mins[3], float maxs[3], float rot[3][3]);
int (*aw_chim_place_shift)(unsigned pid, const float *d, int relink);
int (*aw_chim_place_turn)(unsigned pid, const float *d, float *now);
int (*aw_chim_place_origin)(unsigned pid, float *out);

static int		available;			/* chim/world.cwi exists */
static int		active;				/* the current map is a CHIM frame */
static int		map_room;			/* the current map is a room map (AREA-CHANGE-MEMORY-64: freed in full at MapEnd) */
static char		frame_map[MAX_QPATH];	/* its name while active (FrameMap: the shared conversion), else empty */
static int		primed, tick_frame = -1;
static int		map_bank = -1, cache_bank = -1;
static void		*cache_memory;
static long		cache_bytes;
/* Automatic extra memory (Chim_MemoryStart): its banks, their bytes, the
 * free and total Fast RAM measured, and what happened (memory_state). */
static cvar_t	aw_autoram = {"aw_autoram", "1", true};
#define AUTO_BANKS	(CHIM_ZONE_BANKS - 2)
static void		*auto_memory[AUTO_BANKS];
static unsigned long	auto_size[AUTO_BANKS], auto_bytes, memory_free, memory_total;
static int		auto_banks[AUTO_BANKS], auto_count, memory_decided, memory_notice, cache_manual;
static const char	*memory_state = "not measured";
/* A room's extra memory (Chim_RoomGrow, ROOM-AKULAKHAN-HEAP-52): a bank of
 * the Fast RAM still free, a bank of the Hunk's rest and, last, a bank of the
 * Hunk's share kept for play, taken only when the room's models do not fit,
 * all given back at the next map (RoomGrowEnd). */
static void		*room_memory;
static unsigned long	room_size;
static int		room_bank = -1, room_hunk_bank = -1, room_play_bank = -1, room_atexit;
static long		room_hunk_bytes;
/* Fast RAM queries: 0 free, 1 largest block, 2 total (exec AvailMem on the
 * Amiga; a native test sets its own; none: no extra memory). */
unsigned long	(*chim_fast_avail)(int which);
void		*(*chim_fast_alloc)(unsigned long bytes);
void		(*chim_fast_free)(void *memory, unsigned long bytes);
/* Before a large block is sized from the free Fast RAM (the automatic cache banks, -chimcache, a room's growth) the
 * engine gives back what it holds for the session and can make again on demand: aw_fastrelease.c's releasers (the
 * skeletal actors' animation tables and posed frames first, aw_skel_release.c; SKEL-ROOM-AFTER-TOWN-52). */
static void MemoryLine (void);
static chim_user_t	buffer_user, index_user;
static chim_pack_t	open_files[CHIM_HANDLES_MAX];
static int			open_rows[CHIM_HANDLES_MAX];
static unsigned long	open_stamp[CHIM_HANDLES_MAX], open_clock;
/* ROOM-FIRST-LOAD-SLOW-67: the handles that may be open (CHIM_OPEN_FILES, chim_room_handles while a room loads); this
 * load's extra handles: opened, the most open at once, the Fast RAM exec counted them taking (each open's own
 * difference, the stdio buffer, the FILE and the DOS handle) and what it counted coming back at the narrowing. */
static int			open_limit = CHIM_OPEN_FILES, wide_opened, wide_most;
static unsigned long	wide_taken, wide_given;
static char		failure[64];
static int		hunk_mark = -1;
/* The whole-map Hunk rule (CHIM-ZONE-RESERVE-EARLY-33): the zone is taken
 * before the map's entities and per-map allocations load, so it leaves room
 * for what follows: the frame map's statement ("_chim_hunk_rest" BYTES, the
 * builder's model of the Hunk the map uses after the zone), or what this map
 * was measured to use when it last loaded in this session, whichever is
 * larger. After loading, the engine measures it and says so when the gap
 * ends under chim_reserve_kib. */
int AW_HeapLoadPeak (void);
static int		zone_taken_at;		/* Hunk low + high right after the zone was taken */
static int		zone_bytes, rest_stated, rest_used, rest_checked;
/* The far terrain loaded before a later step failed: it stays as the map's
 * floor and horizon (H15), with the zone's Hunk below it kept for the map. */
static int		far_only, keep_far;
#define CHIM_REST_MAPS	8
static struct { char map[MAX_QPATH]; int bytes; } rest_seen[CHIM_REST_MAPS];
static int		rest_next;

static int RestMeasured (const char *map)
{
	int i;
	for (i=0 ; i<CHIM_REST_MAPS ; i++)
		if (rest_seen[i].map[0] && !strcmp (rest_seen[i].map, map))
			return rest_seen[i].bytes;
	return 0;
}

static void RestRemember (const char *map, int bytes)
{
	int i;
	for (i=0 ; i<CHIM_REST_MAPS && strcmp (rest_seen[i].map, map) ; i++)
		;
	if (i < CHIM_REST_MAPS)
	{
		/* The most this map has used: loads differ by a few KiB (a temporary
		 * high-end block at the peak), and following the last one would let
		 * the zone grow back into the gap on the next load. */
		if (bytes > rest_seen[i].bytes)
			rest_seen[i].bytes = bytes;
		return;
	}
	i = rest_next;
	rest_next = (rest_next + 1) % CHIM_REST_MAPS;
	Q_strcpy_bounded (rest_seen[i].map, map, sizeof (rest_seen[i].map));
	rest_seen[i].bytes = bytes;
}
/* CHIM work per host frame (the ring tick and the client link), for dbg
 * rcount: the longest frame since the last line, in microseconds. */
static double	work_frame, work_worst;
static int		work_framecount = -1;

/* ---------------------------------------------------------------- packs */

/* The store folder of every pack path (Chim_StoreSelect). */
static char		store_name[CHIM_STORE_CHARS+1] = CHIM_STORE_DEFAULT;
/* ROOM-FIRST-LOAD-SLOW-67: the size the next COM_FOpenFile expects (Chim_File: the index's size of a large file-table
 * file, chim_open_examine_kib), else -1. The Amiga's COM_FindFileIn (common.c) then asks the file system for the
 * length and seeks to the end only when it disagrees. Defined here so the host tests that link chim_world.c without
 * common.c need no stub of it. */
long			com_fopen_expect = -1;

const char *Chim_Store (void)
{
	return store_name;
}

/* STORAGE-AUDIT-SINGLE-PARTITION-77: the packed form of the open file in each slot (aw_blockfile.h). A file of the
 * index's file table that is not of the index's length on the disk is a packed one, or the open fails; whatever reads
 * it goes through Chim_PackReadRaw or StreamRead below and sees its true bytes. */
static aw_blockfile_t	open_blocks[CHIM_HANDLES_MAX];

static aw_blockfile_t *Packed (const chim_pack_t *pack)
{
	int i;
	for (i=0 ; i<CHIM_HANDLES_MAX ; i++)
		if (pack == &open_files[i])
			return open_blocks[i].table ? &open_blocks[i] : NULL;
	return NULL;
}

/* model.c: BYTES of the streamed model's file at AT (counted from the handle's own start). -1: not a packed file */
extern int (*aw_brush_stream_read)(FILE *file, long at, void *out, long bytes);
static int StreamRead (FILE *file, long at, void *out, long bytes)
{
	int i;
	for (i=0 ; i<CHIM_HANDLES_MAX ; i++)
		if (open_files[i].file == file && open_blocks[i].table)
			return AW_BlockfileRead (&open_blocks[i], at - open_files[i].base, out, bytes);
	return -1;
}

int Chim_PackOpen (chim_pack_t *pack, const char *relative)
{
	FILE *f = NULL;
	int bytes;

	memset (pack, 0, sizeof(*pack));
	pack->row = -1;
	if (strlen (relative) > CHIM_PATH_CHARS ||
		!ChimFormat_StorePath (pack->path, sizeof(pack->path), store_name, relative))
		return 0;
	bytes = COM_FOpenFile (pack->path, &f);
	if (!f)
		return 0;
	pack->file = f;
	pack->base = ftell (f);
	pack->bytes = bytes;
	if (pack->base < 0 || bytes < 0)
	{
		Chim_PackClose (pack);
		return 0;
	}
	return 1;
}

void Chim_PackClose (chim_pack_t *pack)
{
	aw_blockfile_t *blocks = Packed (pack);
	if (blocks)
		AW_BlockfileClose (blocks);
	if (pack->file)
		fclose (pack->file);
	pack->file = NULL;
}

/* The disk read itself (the prefetch reads ahead through it, uncounted). In
 * slices, the music and the mixer serviced between them (AUDIO-LOAD-29: a CHIM
 * room or frame loads for seconds under the plaque, one model or chunk image
 * up to megabytes in one read), as model.c AW_LoadRead: 4 KiB slices while a
 * load plays the music (the OST's own stream reads get the disk between
 * them), 64 KiB in play, where the tick does nothing. */
int Chim_PackReadRaw (chim_pack_t *pack, long offset, void *out, long bytes)
{
	char *at = (char *)out;
	long take, limit;
	aw_blockfile_t *blocks;
	if (!pack->file || offset < 0 || bytes < 0 || offset > pack->bytes || bytes > pack->bytes - offset)
		return 0;
	if ((blocks = Packed (pack)) != NULL)
	{
		if (AW_BlockfileRead (blocks, offset, out, bytes))
			return 1;
		/* a failed load is tried again (chim_chunks.c): said at the 1st, 2nd, 4th, 8th ... failure of the session */
		if (!(aw_blockfile_count.failed & (aw_blockfile_count.failed-1)))
			Con_Printf ("CHIM: %s: %ld bytes at %ld cannot be unpacked: %s (%lu so far)\n", pack->path, bytes, offset,
				AW_BlockfileWhy (), aw_blockfile_count.failed);
		return 0;
	}
	if (fseek (pack->file, pack->base + offset, SEEK_SET))
		return 0;
	while (bytes > 0)
	{
		limit = aw_loading_music ? 4096 : 65536;
		take = bytes > limit ? limit : bytes;
		if (fread (at, 1, (size_t)take, pack->file) != (size_t)take)
			return 0;
		at += take;
		bytes -= take;
		if (aw_load_audio_tick)
			aw_load_audio_tick ();
	}
	return 1;
}

/* A read of a file-table file whose bytes the prefetch holds is copied from
 * spare Fast RAM (chim_prefetch.c, the same bytes); every other read goes to
 * the disk and is counted (dbg rcount "rd", the "chim" loads line). */
int Chim_PackRead (chim_pack_t *pack, long offset, void *out, long bytes)
{
	double spike_t0;
	int ok;
	if (!pack->file || offset < 0 || bytes < 0 || offset > pack->bytes || bytes > pack->bytes - offset)
		return 0;
	if (pack->row >= 0 && ChimPrefetch_Read (pack->row, offset, out, bytes))
	{
		chim_world.prefetch_hits++;
		return 1;
	}
	AW_SPIKE_BEGIN (spike_t0);
	ok = Chim_PackReadRaw (pack, offset, out, bytes);
	AW_SPIKE_END (AW_SP_READ, spike_t0, ok ? bytes : 0);
	if (ok)
	{
		chim_world.bytes_read += bytes;
		chim_world.reads++;
	}
	return ok;
}

/* Open file ROW into SLOT (closing what it held), its size checked against the index. */
static chim_pack_t *OpenSlot (int slot, int row)
{
	int opened;
	long expect;
	if (open_files[slot].file)
		Chim_PackClose (&open_files[slot]);
	/* ROOM-FIRST-LOAD-SLOW-67: a large file takes its length from the file system, not a seek to its end */
	expect = (long)chim_world.file[row].bytes;
	com_fopen_expect = chim_open_examine_kib.value >= 0 && expect >= (long)chim_open_examine_kib.value * 1024 ? expect : -1;
	opened = Chim_PackOpen (&open_files[slot], Chim_FilePath (row));
	com_fopen_expect = -1;
	if (!opened)
		return NULL;
	if ((unsigned long)open_files[slot].bytes != chim_world.file[row].bytes)
	{
		/* shorter than the index says: packed, or damaged */
		if (open_files[slot].bytes > expect || !AW_BlockfileOpen (&open_blocks[slot], open_files[slot].file,
			open_files[slot].base, open_files[slot].bytes, expect, row))
		{
			Con_Printf ("CHIM: %s is %ld bytes, not %ld, and no packed file: %s\n", open_files[slot].path,
				open_files[slot].bytes, expect, open_files[slot].bytes > expect ? "longer" : AW_BlockfileWhy ());
			Chim_PackClose (&open_files[slot]);
			return NULL;
		}
		open_files[slot].bytes = expect;
	}
	chim_world.opens++;
	open_files[slot].row = row;
	open_rows[slot] = row;
	open_stamp[slot] = ++open_clock;
	return &open_files[slot];
}

/* ROOM-FIRST-LOAD-SLOW-67: past a room load (open_limit back at CHIM_OPEN_FILES) the handles in the slots past it
 * close; one a stream still holds stays until the stream lets go (the next Chim_File closes it). Returns how many
 * stay. */
static int FilesTrim (void)
{
	int i, left = 0;
	for (i=CHIM_OPEN_FILES ; i<CHIM_HANDLES_MAX ; i++)
		if (open_files[i].file)
		{
			if (open_files[i].pins)
				left++;
			else
				Chim_PackClose (&open_files[i]);
		}
	return left;
}

/* A file of the index's file table, opened on demand; a few stay open (the
 * least recently used closes), and every open checks the recorded size. */
chim_pack_t *Chim_File (int row)
{
	int i, slot;
	if (row < 0 || row >= chim_world.files)
		return NULL;
	if (open_limit <= CHIM_OPEN_FILES)
		FilesTrim ();
	for (i=0 ; i<CHIM_HANDLES_MAX ; i++)
		if (open_files[i].file && open_rows[i] == row)
		{
			open_stamp[i] = ++open_clock;
			return &open_files[i];
		}
	/* The least recently used file that no load holds; none free: the
	 * open fails (the asking load waits), never a pinned handle closes. */
	slot = -1;
	for (i=0 ; i<open_limit ; i++)
		if (!open_files[i].file)
		{
			slot = i;
			break;
		}
		else if (!open_files[i].pins && (slot < 0 || open_stamp[i] < open_stamp[slot]))
			slot = i;
	if (slot < 0)
		return NULL;
	return OpenSlot (slot, row);
}

/* ROOM-FIRST-LOAD-SLOW-67: the largest free Fast RAM block an extra handle of a room load needs before it opens. Its
 * 16 KiB stdio buffer (common.c setvbuf) and its FILE come from the C library's own malloc, which takes 32,760-byte
 * blocks from exec and stops the game when AllocMem fails (SDK-MALLOC-TRAPS-52, aw_tryalloc.h; no AW_TryMalloc covers
 * the library's own buffers). An extra handle is a speed-up: it opens only while a quarter of the 2 MiB a room's
 * growth keeps (CHIM_ROOM_KEEP) is still free in one block, and a read without one uses the handles there are. */
#define CHIM_HANDLE_FLOOR	(512UL*1024)

chim_pack_t *Chim_FileAt (int row, long offset)
{
	int i, best = -1, count = 0, slot;
	long at, to, walk, best_walk = 0, best_gap = 0, gap;
	unsigned long before, after;
	chim_pack_t *pack;
	if (open_limit <= CHIM_OPEN_FILES || row < 0 || row >= chim_world.files || offset < 0)
		return Chim_File (row);
	/* The handle of the file that walks the fewest extension blocks to OFFSET: a seek forward walks from the handle's
	 * block, a seek back past its block from the file's start (none of those counts); a stream's own handle is never
	 * moved (its next lump follows). */
	for (i=0 ; i<open_limit ; i++)
	{
		if (!open_files[i].file)
			continue;
		count++;
		if (open_rows[i] != row || open_files[i].pins || (at = ftell (open_files[i].file) - open_files[i].base) < 0)
			continue;
		/* on the disk: a packed file's place is its block's */
		to = open_blocks[i].table ? AW_BlockfileWhere (&open_blocks[i], offset) : offset;
		walk = to / CHIM_FFS_SPAN - at / CHIM_FFS_SPAN;
		gap = to >= at ? to - at : at - to;
		if (walk >= 0 && (best < 0 || walk < best_walk || (walk == best_walk && gap < best_gap)))
		{
			best = i;
			best_walk = walk;
			best_gap = gap;
		}
	}
	if (best >= 0)
	{
		open_stamp[best] = ++open_clock;
		return &open_files[best];
	}
	/* None: one more handle of the file while the load allows it and the Fast RAM has room, so the others keep their
	 * places; else the least recently used (Chim_File: the file's handle when it has one, a stream's included). */
	if (count < open_limit && (!chim_fast_avail || chim_fast_avail (1) >= CHIM_HANDLE_FLOOR))
	{
		for (slot=0 ; slot<open_limit && open_files[slot].file ; slot++)
			;
		before = chim_fast_avail ? chim_fast_avail (0) : 0;
		pack = slot < open_limit ? OpenSlot (slot, row) : NULL;
		if (pack)
		{
			after = chim_fast_avail ? chim_fast_avail (0) : 0;
			wide_taken += before > after ? before - after : 0;
			wide_opened++;
			if (count + 1 > wide_most)
				wide_most = count + 1;
			return pack;
		}
	}
	return Chim_File (row);
}

void Chim_FilesWiden (void)
{
	int n = (int)chim_room_handles.value;
	open_limit = n > CHIM_HANDLES_MAX ? CHIM_HANDLES_MAX : n > CHIM_OPEN_FILES ? n : CHIM_OPEN_FILES;
	wide_opened = wide_most = 0;
	wide_taken = wide_given = 0;
}

/* The end of a room load's try, whatever its outcome: back to CHIM_OPEN_FILES handles, the extra ones closed (a
 * stream's when it lets go), with a console line of what they took. */
void Chim_FilesNarrow (const char *room)
{
	unsigned long before;
	int left;
	if (open_limit <= CHIM_OPEN_FILES)
		return;
	open_limit = CHIM_OPEN_FILES;
	before = chim_fast_avail ? chim_fast_avail (0) : 0;
	left = FilesTrim ();
	if (chim_fast_avail && chim_fast_avail (0) > before)
		wide_given = chim_fast_avail (0) - before;
	if (wide_opened)
		Con_Printf ("CHIM: room %s: %ld more pack handles opened, %ld open at most; Fast RAM %lu bytes taken by their"
			" opens, %lu given back; %ld still held by a stream\n", room ? room : "?", (long)wide_opened, (long)wide_most,
			wide_taken, wide_given, (long)left);
}

/* The handles open now; EXTRA: how many of them are past CHIM_OPEN_FILES (the host tests). */
int Chim_FilesOpen (int *extra)
{
	int i, n = 0;
	if (extra)
		*extra = 0;
	for (i=0 ; i<CHIM_HANDLES_MAX ; i++)
		if (open_files[i].file)
		{
			n++;
			if (extra && i >= CHIM_OPEN_FILES)
				(*extra)++;
		}
	return n;
}

void Chim_FilesClose (void)
{
	int i;
	for (i=0 ; i<CHIM_HANDLES_MAX ; i++)
	{
		Chim_PackClose (&open_files[i]);
		open_files[i].pins = 0;
	}
	open_limit = CHIM_OPEN_FILES;
}

/* The builder's name for a file row: frames/x+04/y-12/frame.ccf,
 * frames/x+04/y-12/s07.ccs or frames/x+04/y-12/g1/s111.ccs (no printf
 * flags the Amiga C library may lack). */
static char	kept_paths[CHIM_PATH_KEPT][CHIM_PATH_CHARS+1];
static int	kept_count;

static char *PutText (char *o, const char *t)
{
	while (*t)
		*o++ = *t++;
	return o;
}

static char *PutNumber (char *o, long v, int sign, int digits)
{
	char d[12];
	int n = 0;
	if (sign)
		*o++ = v < 0 ? '-' : '+';
	if (v < 0)
		v = -v;
	do
	{
		d[n++] = (char)('0' + v % 10);
		v /= 10;
	} while (v && n < 11);
	while (n < digits && n < 11)
		d[n++] = '0';
	while (n)
		*o++ = d[--n];
	return o;
}

static void RowPath (const chim_file_row_t *f, char *out)
{
	char *o = PutText (out, "frames/x");
	o = PutNumber (o, f->cx, 1, 2);
	o = PutText (o, "/y");
	o = PutNumber (o, f->cy, 1, 2);
	if (!strcmp (f->kind, "FRAM"))
		o = PutText (o, "/frame.ccf");
	else
	{
		if (f->group >= 0)
		{
			o = PutText (o, "/g");
			o = PutNumber (o, f->group, 0, 1);
		}
		o = PutText (o, "/s");
		o = PutNumber (o, f->sector, 0, f->digits);
		o = PutText (o, ".ccs");
	}
	*o = 0;
}

const char *Chim_FilePath (int row)
{
	static char path[CHIM_PATH_CHARS+16];
	const chim_file_row_t *f;
	if (row < 0 || row >= chim_world.files)
		return "";
	f = &chim_world.file[row];
	if (chim_world.paths)
		return chim_world.paths + row*(CHIM_PATH_CHARS+1);
	if (f->kept)
		return kept_paths[f->kept-1];
	RowPath (f, path);
	return path;
}

/* A decoded row of the table into the engine's row: the path is written
 * again from the row when that gives it back exactly; else it is kept. */
static int CompactRow (const chim_file_t *in, chim_file_row_t *f, int row)
{
	char derived[CHIM_PATH_CHARS+16];
	const char *leaf = strrchr (in->path, '/'), *g;
	int digits = 0;
	memcpy (f->kind, in->kind, sizeof(f->kind));
	f->cx = (short)in->cx;
	f->cy = (short)in->cy;
	f->sector = (unsigned short)in->sector;
	f->bytes = in->bytes;
	f->crc = in->crc;
	f->entries = in->entries;
	f->group = -1;
	f->kept = 0;
	if (leaf && leaf[1] == 's')
		for (digits=0 ; leaf[2+digits] >= '0' && leaf[2+digits] <= '9' ; digits++)
			;
	f->digits = (unsigned char)(digits > 0 && digits < 8 ? digits : 2);
	g = strstr (in->path, "/g");
	if (g && g[2] >= '0' && g[2] <= '9' && g[3] == '/')
		f->group = (signed char)(g[2] - '0');
	if (chim_world.paths)
	{
		memcpy (chim_world.paths + row*(CHIM_PATH_CHARS+1), in->path, CHIM_PATH_CHARS+1);
		return 1;
	}
	RowPath (f, derived);
	if (!strcmp (derived, in->path))
		return 1;
	if (kept_count >= CHIM_PATH_KEPT)
	{
		Con_Printf ("CHIM: chim/world.cwi has more than %ld file paths of a form the engine does not write again (%s); build with CHIM_INDEX_KEEP_PATHS 1\n",
			(long)CHIM_PATH_KEPT, in->path);
		return 0;
	}
	memcpy (kept_paths[kept_count], in->path, CHIM_PATH_CHARS+1);
	f->kept = (unsigned char)(++kept_count);
	return 1;
}

int Chim_FileRow (const char *kind, int cx, int cy, int sector)
{
	int i;
	for (i=0 ; i<chim_world.files ; i++)
		if (!strcmp (chim_world.file[i].kind, kind) && chim_world.file[i].cx == cx &&
			chim_world.file[i].cy == cy && chim_world.file[i].sector == sector)
			return i;
	return -1;
}

/* ---------------------------------------------------------------- index */

/* One table of the index, decoded in pieces through the loading buffer. */
static int ReadTable (chim_pack_t *pack, unsigned at, unsigned count, int row_bytes, int kind, void *out)
{
	byte *raw = chim_world.buffer;
	unsigned i, per = (unsigned)(chim_world.buffer_bytes / row_bytes), n;
	for (i=0 ; i<count ; i+=n)
	{
		n = count - i < per ? count - i : per;
		if (!Chim_PackRead (pack, at + i*row_bytes, raw, (long)n*row_bytes))
			return 0;
		for (per=0 ; per<n ; per++)
		{
			const byte *p = raw + per*row_bytes;
			if (kind == 0)
			{
				chim_file_t row;
				if (!ChimFormat_File (p, &row) || !CompactRow (&row, (chim_file_row_t *)out + i + per, (int)(i + per)))
					return 0;
			}
			if (kind == 1)
				ChimFormat_ModelDir (p, (chim_asset_t *)out + i + per);
			if (kind == 2)
				ChimFormat_TextureDir (p, (chim_asset_t *)out + i + per);
		}
		per = (unsigned)(chim_world.buffer_bytes / row_bytes);
	}
	return 1;
}

/* Every model and texture lies inside the file its row names. */
static int AssetsValid (const chim_asset_t *a, unsigned count)
{
	unsigned i;
	for (i=0 ; i<count ; i++)
		if (a[i].file >= chim_world.files || strcmp (chim_world.file[a[i].file].kind, "SECT") ||
			(a[i].offset & 3) || a[i].offset < CHIM_HEADER_BYTES ||
			a[i].bytes > chim_world.file[a[i].file].bytes - a[i].offset || a[i].render > a[i].bytes)
			return 0;
	return 1;
}

/* The decoded index kept in spare Fast RAM across maps (CHIM-CROSSING-SYNC-LOAD-43):
 * every map of the world reads the same chim/world.cwi, so with the prefetch
 * on and banks that survive a map change it is read once per start and
 * checked against the file's size and head on every later map. */
static int		index_resident;
static byte		index_head[CHIM_HEADER_BYTES + CHIM_SETTINGS_BYTES + CHIM_TOC_BYTES];
static long		index_file_bytes;
static chim_world_t	index_saved;		/* the index fields of chim_world after the read */
static unsigned long	index_reused;

static void IndexDrop (void)
{
	if (index_resident && index_user.data)
	{
		ChimZone_Unlock (index_user.data);
		ChimZone_Free (&index_user);
	}
	index_resident = 0;
}

static void IndexFields (chim_world_t *to, const chim_world_t *from)
{
	to->settings = from->settings;
	to->toc = from->toc;
	to->files = from->files;
	to->file = from->file;
	to->paths = from->paths;
	to->models = from->models;
	to->textures = from->textures;
	to->model = from->model;
	to->texture = from->texture;
	to->model_slot = from->model_slot;
	to->texture_slot = from->texture_slot;
	to->minor = from->minor;
}

/* Alternative models (TREES-DEPTH-56, tools/chim/alt_models.py): the store's
 * alt-models.bin pairs (base model id, alternative id) per method; the setting
 * aw_tree_crowns (0 = the original models, 1 = star crowns, 2 = sprite crowns)
 * picks the method at the index read, and the chunk loader takes the
 * alternative id (Chim_AltModel). A store without the file, or the setting 0,
 * leaves every id as it is. Format (big-endian): 'AWA1', u32 methods; per
 * method u8 value, 3 pad bytes, u32 pairs, pairs x (u32 base, u32 alt) sorted. */
#define CHIM_ALT_MAX	1024
static cvar_t	aw_tree_crowns = {"aw_tree_crowns", "0", true};
static unsigned	alt_base[CHIM_ALT_MAX], alt_id[CHIM_ALT_MAX];
static int		alt_count, alt_method = -1;

static unsigned AltWord (const byte *p)
{
	return ((unsigned)p[0]<<24) | ((unsigned)p[1]<<16) | ((unsigned)p[2]<<8) | p[3];
}

static void ReadAltModels (void)
{
	chim_pack_t pack;
	byte b[8];
	unsigned methods, m, n, i;
	long at = 8;
	int want = (int)aw_tree_crowns.value;
	alt_count = 0;
	alt_method = want;
	if (want <= 0 || !Chim_PackOpen (&pack, "alt-models.bin"))
		return;
	if (!Chim_PackRead (&pack, 0, b, 8) || memcmp (b, "AWA1", 4))
		goto done;
	methods = AltWord (b+4);
	for (m=0 ; m<methods && m<16 ; m++)
	{
		if (!Chim_PackRead (&pack, at, b, 8))
			goto done;
		n = AltWord (b+4);
		at += 8;
		if (b[0] != want)
		{
			at += (long)n*8;
			continue;
		}
		for (i=0 ; i<n && i<CHIM_ALT_MAX ; i++, at+=8)
		{
			if (!Chim_PackRead (&pack, at, b, 8))
				goto done;
			alt_base[i] = AltWord (b);
			alt_id[i] = AltWord (b+4);
			if (alt_id[i] >= chim_world.models || alt_base[i] >= chim_world.models || (i && alt_base[i] <= alt_base[i-1]))
			{
				alt_count = 0;
				goto done;
			}
		}
		alt_count = (int)i;
		break;
	}
done:
	Chim_PackClose (&pack);
}

/* The model id a placement draws with under the setting: the alternative of BASE
 * when the store pairs one for the method in use, else BASE. */
unsigned Chim_AltModel (unsigned base)
{
	int lo = 0, hi = alt_count;
	while (lo < hi)
	{
		int mid = (lo + hi) >> 1;
		if (alt_base[mid] == base)
			return alt_id[mid];
		if (alt_base[mid] < base)
			lo = mid + 1;
		else
			hi = mid;
	}
	return base;
}

/* world.cwi: header, settings, table of contents, then the file table and
 * the model and texture directories, kept in the zone while the map runs.
 * Names are not read: the engine finds models and textures by id. */
static int ReadIndex (void)
{
	chim_pack_t pack;
	byte head[CHIM_HEADER_BYTES + CHIM_SETTINGS_BYTES + CHIM_TOC_BYTES];
	chim_header_t h;
	chim_toc_t *t = &chim_world.toc;
	int ok = 0, size;

	if (!Chim_PackOpen (&pack, "world.cwi"))
		return 0;
	if (!Chim_PackRead (&pack, 0, head, sizeof(head)))
		goto done;
	if (index_resident && (!ChimPrefetch_Active () || !index_user.data))
		IndexDrop ();
	if (index_resident && pack.bytes == index_file_bytes && !memcmp (head, index_head, sizeof(head)))
	{
		/* The same world: the decoded tables are still in RAM. The slots
		 * start empty as after a fresh read and take the models and textures
		 * the banks kept (ChimModels_IndexSlots). */
		IndexFields (&chim_world, &index_saved);
		memset (chim_world.model_slot, 0, chim_world.models*sizeof(chim_model_t *));
		memset (chim_world.texture_slot, 0, chim_world.textures*sizeof(texture_t *));
		ChimModels_IndexSlots ();
		index_reused++;
		ok = 1;
		goto done;
	}
	IndexDrop ();
	if (!ChimFormat_Header (head, pack.bytes, "INDX", &h))
	{
		/* Said with the version found: a world of another format is refused
		 * whole, never read in part. */
		if (!memcmp (head, "CHIM", 4))
			Con_Printf ("CHIM: chim/world.cwi is world format %ld.%ld; this engine reads %ld.%ld to %ld.%ld\n",
				(long)ChimFormat_U16 (head+8), (long)ChimFormat_U16 (head+10), (long)CHIM_FORMAT_MAJOR,
				(long)CHIM_FORMAT_MINOR_OLDEST, (long)CHIM_FORMAT_MAJOR, (long)CHIM_FORMAT_MINOR);
		goto done;
	}
	chim_world.minor = h.minor;
	if (!ChimFormat_Settings (head + CHIM_HEADER_BYTES, &chim_world.settings))
		goto done;
	ChimFormat_Toc (head + CHIM_HEADER_BYTES + CHIM_SETTINGS_BYTES, t);
	if (t->files_at != sizeof(head) || t->files != h.count || t->files < 1 || t->files > CHIM_MAX_FILES ||
		t->models_at != t->files_at + t->files*CHIM_FILE_BYTES || t->models > 65536 ||
		t->order_at != t->models_at + t->models*CHIM_MODEL_DIR_BYTES ||
		t->textures_at != t->order_at + 4*t->models || t->textures > 65536 ||
		t->names_at != t->textures_at + t->textures*CHIM_TEXTURE_DIR_BYTES || t->names_at > h.bytes ||
		t->models != chim_world.settings.models || t->textures != chim_world.settings.textures)
		goto done;
	size = t->files*sizeof(chim_file_row_t) + (t->models + t->textures)*sizeof(chim_asset_t) +
		t->models*sizeof(chim_model_t *) + t->textures*sizeof(texture_t *) +
		(CHIM_INDEX_KEEP_PATHS ? t->files*(CHIM_PATH_CHARS+1) : 0);
	/* With the prefetch on, in RAM that survives the map (else, or when it
	 * has no room: the map's zone, the first method). */
	if (ChimPrefetch_Active () && ChimZone_AllocPersistent (&index_user, size, CHIM_KIND_INDEX, 0))
		index_resident = 1;
	else if (!ChimZone_Alloc (&index_user, size, CHIM_KIND_INDEX, 0))
		goto done;
	ChimZone_Lock (index_user.data);
	/* Pointers first: every table stays aligned for its type. */
	chim_world.model_slot = index_user.data;
	chim_world.texture_slot = (texture_t **)(chim_world.model_slot + t->models);
	chim_world.model = (chim_asset_t *)(chim_world.texture_slot + t->textures);
	chim_world.texture = chim_world.model + t->models;
	chim_world.file = (chim_file_row_t *)(chim_world.texture + t->textures);
	chim_world.paths = CHIM_INDEX_KEEP_PATHS ? (char *)(chim_world.file + t->files) : NULL;
	kept_count = 0;
	chim_world.files = (int)t->files;
	chim_world.models = t->models;
	chim_world.textures = t->textures;
	if (!ReadTable (&pack, t->files_at, t->files, CHIM_FILE_BYTES, 0, chim_world.file) ||
		!ReadTable (&pack, t->models_at, t->models, CHIM_MODEL_DIR_BYTES, 1, chim_world.model) ||
		!ReadTable (&pack, t->textures_at, t->textures, CHIM_TEXTURE_DIR_BYTES, 2, chim_world.texture) ||
		!AssetsValid (chim_world.model, t->models) || !AssetsValid (chim_world.texture, t->textures))
		goto done;
	/* Models and textures kept from an earlier map (the cache bank). */
	ChimModels_IndexSlots ();
	if (index_resident)
	{
		memcpy (index_head, head, sizeof(head));
		index_file_bytes = pack.bytes;
		IndexFields (&index_saved, &chim_world);
	}
	ok = 1;
done:
	if (!ok && index_resident)
		IndexDrop ();
	Chim_PackClose (&pack);
	if (ok)
		ReadAltModels ();
	else
		alt_count = 0;
	return ok;
}

/* ------------------------------------------------- a room's extra memory */

static void AtExitRoom (void)
{
	if (room_memory && chim_fast_free)
		chim_fast_free (room_memory, room_size);
	room_memory = NULL;
}

/* MapEnd, after the transient banks are dropped: the room's Fast RAM goes
 * back to the system (its Hunk bank goes with the map's Hunk). */
static void RoomGrowEnd (void)
{
	if (room_bank >= 0)
		ChimZone_DropBank (room_bank);
	if (room_hunk_bank >= 0)
		ChimZone_DropBank (room_hunk_bank);
	if (room_play_bank >= 0)
		ChimZone_DropBank (room_play_bank);
	AtExitRoom ();
	room_size = 0;
	room_bank = room_hunk_bank = room_play_bank = -1;
	room_hunk_bytes = 0;
}

/* A CHIM room map holds nothing but its room: when its record, a model or a
 * texture finds no room in the map's zone and the cache banks (chim_room.c),
 * the room grows once by each of three steps, in this order, and the load is
 * tried again (ROOM-AKULAKHAN-HEAP-52):
 * 1. a bank of the Fast RAM still free: its largest block less
 *    CHIM_ROOM_KEEP, whole MiB (ChimZone_RoomStep), with Extra RAM on
 *    (aw_autoram 1) and a Fast RAM query; it leaves Quake's cache (actors,
 *    sounds: the Hunk's gap) as it is;
 * 2. the rest of the Hunk past the zone, as much as the whole-map rule allows:
 *    chim_reserve_kib kept, what the map loads after the zone (the larger of
 *    CHIM_ROOM_REST_KIB and the map's own statement) and what its play takes
 *    for a while (CHIM_ROOM_PLAY_KIB: the temporary blocks files are read
 *    into); the room's Hunk gap is then chim_reserve_kib at the map's peak,
 *    as every room has on the 16 MiB baseline's 11 MiB heap. Until v0.0.75
 *    the play was not kept: Akulakhan's Chamber at 32 MB ended its load 6,080
 *    bytes and its end fight 221,312 bytes under the 2 MiB line
 *    (AKULAKHAN-CHAMBER-32MB-STALL-53);
 * 3. that share for play too, only for a room the first two steps left short:
 *    it loads as it did before v0.0.75, the console says the Hunk gap can pass
 *    under chim_reserve_kib, and the heap audit warns when it does.
 * All are transient banks, given back at the next map (RoomGrowEnd). 1: a
 * step added a bank; 0: nothing more to take. A room that fits takes none:
 * the builder's room heap gate (tools/chim/heap.py) counts the first two
 * steps, so a room that needs the third does not pass it. */
int Chim_RoomGrow (const char *name)
{
	unsigned long size;
	long rest;
	void *memory;

	/* -1: not tried for this map; -2: tried, nothing taken */
	if (room_bank == -1)
	{
		room_bank = -2;
		/* the session's re-makeable memory first: at 32 MB Akulakhan's Chamber found only 2 MiB free after Balmora
		 * (its tables and posed frames held) and failed to load; it takes 4 MiB when loaded first */
		if (aw_autoram.value)
		{
			unsigned long given = AW_FastReleaseAll ("a room's models");
			if (given)
				Con_Printf ("CHIM: room %s: %lu KiB of re-makeable session memory given back first\n",
					name ? name : "?", given/1024);
		}
		size = aw_autoram.value && chim_fast_avail && chim_fast_alloc ? ChimZone_RoomStep (chim_fast_avail (1)) : 0;
		if (aw_autoram.value && chim_fast_avail)
			Con_Printf ("CHIM: room %s: %lu KiB of Fast RAM free, largest block %lu KiB: a bank of %lu KiB\n",
				name ? name : "?", chim_fast_avail (0)/1024, chim_fast_avail (1)/1024, size/1024);
		if (size && (memory = chim_fast_alloc (size)) != NULL)
		{
			room_memory = memory;
			room_size = size;
			if (!room_atexit)
				atexit (AtExitRoom);
			room_atexit = 1;
			room_bank = ChimZone_AddBank (memory, (int)size, 0);
			if (room_bank >= 0)
			{
				Con_Printf ("CHIM: room %s: %lu KiB of the free Fast RAM taken for its models until the next map\n",
					name ? name : "?", size/1024);
				return 1;
			}
			room_bank = -2;
			AtExitRoom ();
		}
	}
	if (room_hunk_bank == -1)
	{
		long keep = CHIM_ROOM_REST_KIB * 1024L;
		if (keep < rest_used)
			keep = rest_used;
		room_hunk_bank = -2;
		rest = (long)host_parms.memsize - Hunk_LowMark () - Hunk_HighMark () - (long)chim_reserve_kib.value*1024
			- keep - CHIM_ROOM_PLAY_KIB * 1024L - 64;
		if (rest >= CHIM_ROOM_HUNK_LEAST && rest < 0x7fff0000L)
		{
			rest &= ~15L;
			memory = Hunk_AllocName ((int)rest, "chimroom");
			room_hunk_bank = ChimZone_AddBank (memory, (int)rest, 0);
			if (room_hunk_bank >= 0)
			{
				room_hunk_bytes = rest;
				Con_Printf ("CHIM: room %s: %ld KiB more of the Hunk taken for its models (chim_reserve_kib %ld kept)\n",
					name ? name : "?", rest/1024, (long)chim_reserve_kib.value);
				Con_Printf ("CHIM: room %s: the Hunk keeps %ld KiB for what the map loads after the zone and %ld KiB for its play\n",
					name ? name : "?", keep/1024, (long)CHIM_ROOM_PLAY_KIB);
				return 1;
			}
			room_hunk_bank = -2;
		}
	}
	if (room_play_bank == -1)
	{
		/* 3. the play's share last, so a room that needs it still loads, as it did before v0.0.75; the console says
		 * so, since the map's Hunk gap can then pass under chim_reserve_kib in play (the heap audit's warning) */
		long keep = CHIM_ROOM_REST_KIB * 1024L;
		if (keep < rest_used)
			keep = rest_used;
		room_play_bank = -2;
		rest = (long)host_parms.memsize - Hunk_LowMark () - Hunk_HighMark () - (long)chim_reserve_kib.value*1024
			- keep - 64;
		if (rest >= CHIM_ROOM_HUNK_LEAST && rest < 0x7fff0000L)
		{
			rest &= ~15L;
			memory = Hunk_AllocName ((int)rest, "chimplay");
			room_play_bank = ChimZone_AddBank (memory, (int)rest, 0);
			if (room_play_bank >= 0)
			{
				room_hunk_bytes += rest;
				Con_Printf ("CHIM: room %s: %ld KiB of the Hunk kept for its play taken for its models too: the Hunk gap can "
					"pass under chim_reserve_kib %ld in play\n", name ? name : "?", rest/1024,
					(long)chim_reserve_kib.value);
				return 1;
			}
			room_play_bank = -2;
		}
	}
	return 0;
}

/* ---------------------------------------------------------------- map */

static int KeepModel (void *data, unsigned id)
{
	chim_model_t *cm = data;
	int i;
	(void)id;
	if (!ChimZone_Persistent (cm))
		return 0;
	for (i=0 ; i<cm->model.numtextures ; i++)
		if (cm->model.textures[i] && cm->model.textures[i] != r_notexture_mip &&
			!ChimZone_Persistent (cm->model.textures[i]))
			return 0;
	return 1;
}

static int KeepPersistent (void *data, unsigned id)
{
	(void)id;
	return ChimZone_Persistent (data);
}

static int KeepNothing (void *data, unsigned id)
{
	(void)data;
	(void)id;
	return 0;
}

static void MapEnd (void)
{
	/* AREA-CHANGE-MEMORY-64 (the area change rule): a room's loaded data is freed in full on leaving it; only the
	 * exterior's models and textures stay, unlocked, as the purgeable cache the rule allows. Before, a room's models and
	 * textures in the persistent banks (the automatic Fast RAM banks) stayed too, and a door into another room of the
	 * same store kept the first room's in memory (a store change, town to room, already dropped them). */
	int room_ended = map_room;
	map_room = 0;
	/* The cut groups live in the map's Hunk: never kept past it. */
	ChimCuts_End ();
	if (far_only && !keep_far)
		ChimFar_End ();
	far_only = 0;
	if (!active && map_bank < 0)
		return;
	if (!keep_far)
		ChimFar_End ();
	ChimGraft_End ();
	ChimChunks_End ();
	ChimStatics_End ();
	ChimRoom_End ();
	ChimModels_Abort ();
	Chim_FilesClose ();
	/* A resident index stays (locked) for the next map of the world. */
	if (index_user.data && !index_resident)
	{
		ChimZone_Unlock (index_user.data);
		ChimZone_Free (&index_user);
	}
	chim_world.file = NULL;
	chim_world.paths = NULL;
	chim_world.model = chim_world.texture = NULL;
	chim_world.model_slot = NULL;
	chim_world.texture_slot = NULL;
	chim_world.files = 0;
	chim_world.models = chim_world.textures = 0;
	if (buffer_user.data)
	{
		ChimZone_Unlock (buffer_user.data);
		ChimZone_Free (&buffer_user);
	}
	chim_world.buffer = NULL;
	/* An exterior's shared models and textures kept only where they survive the Hunk; a room's none. */
	ChimZone_EvictKind (CHIM_KIND_MODEL, room_ended ? KeepNothing : KeepModel);
	ChimZone_EvictKind (CHIM_KIND_TEXTURE, room_ended ? KeepNothing : KeepPersistent);
	ChimZone_DropTransient ();
	RoomGrowEnd ();
	map_bank = -1;
	active = primed = 0;
	frame_map[0] = 0;
	tick_frame = -1;
}

/* The stores this image carries (chim_format.h chim_store_table_t): the
 * island's and one per expansion layer the build selected. */
static chim_store_table_t store_table;

static int StoreFileOpens (const char *path, void *ctx)
{
	FILE *f = NULL;
	(void)ctx;
	COM_FOpenFile ((char *)path, &f);
	if (!f)
		return 0;
	fclose (f);
	return 1;
}

int Chim_StoreInImage (const char *name)
{
	return ChimFormat_StoreInTable (&store_table, name, StoreFileOpens, NULL);
}

/* aw_chim_map_store_built: the store named by the map file PATH's worldspawn
 * (BSP29 lump 0, the entities; the first KB holds the worldspawn) is here.
 * A file this cannot read is left to the loader's own refusal (1). */
static int MapStoreBuilt (const char *path)
{
	FILE *f = NULL;
	unsigned char head[12];
	char text[1024], store[CHIM_STORE_CHARS+2];
	long base, offset, length;
	int bytes, got;
	bytes = COM_FOpenFile ((char *)path, &f);
	if (!f)
		return 0;
	base = ftell (f);
	if (bytes < 12 || fread (head, 1, 12, f) != 12)
	{
		fclose (f);
		return 1;
	}
	offset = (long)head[4] | (long)head[5] << 8 | (long)head[6] << 16 | (long)head[7] << 24;
	length = (long)head[8] | (long)head[9] << 8 | (long)head[10] << 16 | (long)head[11] << 24;
	if (offset < 12 || length <= 0 || offset + length > bytes || fseek (f, base + offset, SEEK_SET))
	{
		fclose (f);
		return 1;
	}
	got = (int)fread (text, 1, length < (long)sizeof(text) ? (size_t)length : sizeof(text), f);
	fclose (f);
	if (got <= 0)
		return 1;
	if (!ChimFormat_WorldspawnStore (text, got, store, sizeof(store)))
		return 1;		/* an invalid name: MapBegin refuses it with its reason */
	return Chim_StoreInImage (store);
}

int Chim_StoreSelect (const char *name)
{
	if (!ChimFormat_StoreNameValid (name))
	{
		Con_Printf ("CHIM: store \"%s\" refused: a store name is 1 to %ld of a-z, 0-9 and _\n", name ? name : "",
			(long)CHIM_STORE_CHARS);
		return 0;
	}
	if (!strcmp (name, store_name))
		return 1;
	if (active || map_bank >= 0)
	{
		Con_Printf ("CHIM: store \"%s\" refused while a CHIM map runs\n", name);
		return 0;
	}
	/* Model, texture and file ids belong to one store: nothing kept from the
	 * other one may be found by id again. */
	IndexDrop ();
	ChimZone_EvictKind (CHIM_KIND_MODEL, KeepNothing);
	ChimZone_EvictKind (CHIM_KIND_TEXTURE, KeepNothing);
	ChimPrefetch_StoreChanged ();
	strcpy (store_name, name);
	return 1;
}

/* A frame map's worldspawn key: "_chim_edge" "closed" (world format 0.5,
 * M3): the frame touches no other frame; clip walls stand at its bounds and
 * the player who reaches one is told the area beyond is unavailable. */
static int		edge_closed;
static double	edge_said;
#define CHIM_EDGE_MESSAGE	"Area unavailable"
#define CHIM_EDGE_REACH		16		/* units from the frame's bound: at its clip wall */

static int WorldspawnKey (const char *entities, const char *key, char *value, int size)
{
	const char *end, *at;
	char quoted[48];
	int n = 0;
	if (!entities || *entities != '{' || !(end = strchr (entities, '}')) || strlen (key) > 40)
		return 0;
	sprintf (quoted, "\"%s\"", key);
	if (!(at = strstr (entities, quoted)) || at > end)
		return 0;
	at += strlen (quoted);
	while (at < end && *at != '"')
		at++;
	if (at >= end)
		return 0;
	for (at++ ; at < end && *at != '"' && n < size-1 ; at++)
		value[n++] = *at;
	value[n] = 0;
	return 1;
}

/* A room map with types ("_chim_room_types" "0 1 2", "_chim_room_type_default"
 * "1"; today only the Vivec Arena Pit): the record of the type
 * aw_vivec_arena_pit_type asks for, "<room>t<N>"; the default type and any
 * type the map does not list keep "<room>" (said once on the console). */
static void RoomType (const char *entities, char *room_name, int size)
{
	char types[32], text[8], *at;
	int want, fallback, n;
	if (!WorldspawnKey (entities, "_chim_room_types", types, sizeof(types)))
		return;
	fallback = WorldspawnKey (entities, "_chim_room_type_default", text, sizeof(text)) ? atoi (text) : 0;
	want = (int)aw_vivec_arena_pit_type.value;
	if (want < 0 || want == fallback)
		return;
	for (at = types ; *at ; )
	{
		while (*at == ' ')
			at++;
		if (!*at)
			break;
		n = atoi (at);
		if (n == want && n >= 0 && n <= 9 && (int)strlen (room_name) + 2 <= CHIM_ROOM_NAME_CHARS && (int)strlen (room_name) + 3 <= size)
		{
			sprintf (room_name + strlen (room_name), "t%d", want);
			return;
		}
		while (*at && *at != ' ')
			at++;
	}
	Con_Printf ("CHIM: room %s has no type %d (types %s); its default type %d loads\n", room_name, want, types, fallback);
}

/* "_chim_frame" "X Y" in the map's worldspawn names its CHIM frame (the
 * underscore keeps QuakeC's entity parser from warning about the key). */
static int WorldspawnFrame (const char *entities, int *cx, int *cy)
{
	const char *end, *key;
	if (!entities || *entities != '{' || !(end = strchr (entities, '}')))
		return 0;
	key = strstr (entities, "\"_chim_frame\"");
	if (!key || key > end)
		return 0;
	return Q_sscanf (key + 13, " \"%d %d\"", cx, cy) == 2;
}

/* FIREPIT-FLAMES-62 (aw_guard_torch.c reads the flames of every frame of the
 * window): slot i of the window: 1 when used, its frame and its offset
 * (frame-local -> session); 0 for every slot when the map runs no window. */
int Chim_WindowSlot (int i, int *cx, int *cy, float *offset)
{
	const chim_slot_t *s;
	if (!active || !chim_frame.window || i < 0 || i >= CHIM_WINDOW_SLOTS)
		return 0;
	s = &chim_frame.slot[i];
	if (!s->used)
		return 0;
	*cx = s->cx;
	*cy = s->cy;
	offset[0] = s->offset[0];
	offset[1] = s->offset[1];
	return 1;
}

int Chim_MapFrame (const char *entities, int *cx, int *cy)
{
	return WorldspawnFrame (entities, cx, cy);
}

int Chim_FarOnly (void)
{
	return far_only;
}

/* The map CHIM runs on: the server's, or in demo playback (no server) the
 * client's (DemoMap below). */
static int demo_map;		/* MapBegin runs for a demo (DemoMap) */
static model_t *MapModel (void)
{
	return demo_map ? cl.worldmodel : sv.worldmodel;
}
static const char *MapName (void)
{
	static char name[MAX_QPATH];
	const char *p;
	if (!demo_map)
		return sv.name;
	name[0] = 0;
	if (cl.worldmodel)
	{
		p = strrchr (cl.worldmodel->name, '/');
		Q_strcpy_bounded (name, p ? p + 1 : cl.worldmodel->name, sizeof(name));
		if ((p = strrchr (name, '.')) != NULL)
			name[p - name] = 0;
	}
	return name;
}

static void Fail (const char *why)
{
	int floor = active == 0 && ChimFar_Loaded ();
	strncpy (failure, why, sizeof(failure)-1);
	failure[sizeof(failure)-1] = 0;
	Con_Printf ("CHIM: %s; this map runs without its chunks%s.\n", why,
		floor ? " (its far terrain stays as the floor)" : "");
	active = 1;
	keep_far = floor;
	MapEnd ();
	keep_far = 0;
	far_only = floor;
	/* Nothing else used the Hunk since the bank was taken: give it back
	 * (unless the far terrain above it stays). */
	if (hunk_mark >= 0 && !floor)
		Hunk_FreeToLowMark (hunk_mark);
	hunk_mark = -1;
}

/* A frame map whose CHIM world does not hold its frame is not a playable map
 * (an empty world: all its geometry is in the CHIM world): refused loudly
 * instead of running as a void. Memory shortfalls keep Fail's fallback. */
static void Refuse (int cx, int cy, const char *why)
{
	strncpy (failure, why, sizeof(failure)-1);
	failure[sizeof(failure)-1] = 0;
	active = 1;
	MapEnd ();
	far_only = 0;
	if (hunk_mark >= 0)
		Hunk_FreeToLowMark (hunk_mark);
	hunk_mark = -1;
	Host_Error ("CHIM frame map %s (frame %ld %ld): %s; it is a BSP29 file but not a playable map without its CHIM world",
		MapModel () ? MapModel ()->name : "?", (long)cx, (long)cy, why);
}

static void MapBeginWork (const char *entities, double spike_t0);

static void MapBegin (const char *entities)
{
	double spike_t0;
	AW_SPIKE_BEGIN (spike_t0);
	MapBeginWork (entities, spike_t0);
}

/* MEMORY-EMERGENCY-PURGE-64: a room whose record or models found no room after every growth step ends its load as not
 * enough memory (LF5) with the figures: aw_loadfail.c sets it (the load's memory record, then Host_Error, the emergency
 * purge and the way back); NULL in the host fixtures, and outside a load it returns and the refusal stays as it was. */
void	(*chim_room_short)(const char *room, unsigned long need, unsigned long have);
/* chim_room.c: 1 when the last ChimRoom_Begin failed because its record or models found no room after every growth
 * step, with *NEED the bytes its models need (the store index's estimate) and *HAVE what the zone and its banks give
 * (free plus unlocked); taken once; 0 for any other failure. Declared here, not in chim_local.h, so the header the
 * builder's CHIM stages read keeps its facts (no re-key of the world). */
int	ChimRoom_ShortOfMemory (unsigned long *need, unsigned long *have);

/* A room map (docs/chim/INTERIOR_STORE.md) that cannot load is not a
 * playable map either: its placements are its geometry. */
static void RefuseRoom (const char *name, const char *why)
{
	unsigned long need, have;
	strncpy (failure, why, sizeof(failure)-1);
	failure[sizeof(failure)-1] = 0;
	MapEnd ();
	far_only = 0;
	if (hunk_mark >= 0)
		Hunk_FreeToLowMark (hunk_mark);
	hunk_mark = -1;
	if (ChimRoom_ShortOfMemory (&need, &have) && chim_room_short)
		chim_room_short (name, need, have);
	Host_Error ("CHIM room map %s (room %s): %s", MapModel () ? MapModel ()->name : "?", name, why);
}

static void MapBeginWork (const char *entities, double spike_t0)
{
	int cx = 0, cy = 0, size, free_bytes, is_room;
	void *memory;
	double index_t0;
	char room_name[CHIM_ROOM_NAME_CHARS+2], store[CHIM_STORE_CHARS+2];

	MapEnd ();
	failure[0] = 0;
	ChimPrefetch_MapBegin ();
	if (!available)
		return;
	/* "_chim_room" "<room>": a room map, its placements from the room record
	 * (chim_room.c); else "_chim_frame": a frame map of the exterior world. */
	is_room = WorldspawnKey (entities, "_chim_room", room_name, sizeof(room_name));
	map_room = is_room;		/* what it loads goes in full at its MapEnd, a failed load's too (AREA-CHANGE-MEMORY-64) */
	if (is_room)
		RoomType (entities, room_name, sizeof(room_name));
	/* An exterior frame map's fire lights, before any chunk reads its records
	 * (chim_chunks.c); a room has none (its placements carry their levels). */
	ChimChunks_FireLights (is_room ? NULL : entities);
	if (!is_room && !WorldspawnFrame (entities, &cx, &cy))
		return;
	/* The store the map names ("_chim_world", default chim): its index and
	 * packs (Chim_StoreSelect drops what another store left). */
	if (!WorldspawnKey (entities, "_chim_world", store, sizeof(store)))
		strcpy (store, CHIM_STORE_DEFAULT);
	if (ChimFormat_StoreNameValid (store) && !Chim_StoreInImage (store))
	{
		if (is_room)
			RefuseRoom (room_name, "its store is not in this image (an expansion this build did not select)");
		else
			Refuse (cx, cy, "its store is not in this image (an expansion this build did not select)");
		return;
	}
	if (!Chim_StoreSelect (store))
	{
		if (is_room)
			RefuseRoom (room_name, "its store name is refused");
		else
			Refuse (cx, cy, "its store name is refused");
		return;
	}
	{
		char text[24];
		rest_stated = WorldspawnKey (entities, "_chim_hunk_rest", text, sizeof(text)) ? atoi (text) : 0;
		if (rest_stated < 0)
			rest_stated = 0;
	}
	rest_used = rest_stated;
	if (chim_rest_measured.value >= 2 || (chim_rest_measured.value >= 1 && rest_stated > 0))
		if (RestMeasured (MapName ()) > rest_used)
			rest_used = RestMeasured (MapName ());
	rest_checked = 0;
	size = (int)chim_zone_kib.value * 1024;
	/* Less the zone's own Hunk header and alignment (Hunk_AllocName). */
	free_bytes = host_parms.memsize - Hunk_LowMark () - Hunk_HighMark () - (int)chim_reserve_kib.value*1024 - rest_used - 64;
	if (size > free_bytes)
	{
		/* Said, not silent: the zone is what the Hunk has left once the map
		 * has loaded the rest. */
		Con_Printf ("CHIM: zone %ld KiB of %ld KiB asked (chim_zone_kib): the Hunk keeps chim_reserve_kib %ld and %ld KiB the map loads after the zone (%s)\n",
			(long)(free_bytes > 0 ? free_bytes/1024 : 0), (long)chim_zone_kib.value, (long)chim_reserve_kib.value,
			(long)(rest_used/1024), rest_used == rest_stated ? "stated by the frame map" : "measured on its last load");
		size = free_bytes;
	}
	if (size < CHIM_MIN_ZONE)
	{
		Fail ("not enough Hunk for the CHIM zone");
		return;
	}
	hunk_mark = Hunk_LowMark ();
	size &= ~15;
	memory = Hunk_AllocName (size, "chimzone");
	zone_taken_at = Hunk_LowMark () + Hunk_HighMark ();
	zone_bytes = size;
	map_bank = ChimZone_AddBank (memory, size, 0);
	ChimZone_SetEnds ((int)chim_zone_ends.value * 1024);
	ChimZone_LockedPeak (0, 1);
	ChimZone_LockedPeak (1, 1);
	chim_world.buffer_bytes = (int)chim_buffer_kib.value * 1024;
	if (chim_world.buffer_bytes < CHIM_MIN_BUFFER)
		chim_world.buffer_bytes = CHIM_MIN_BUFFER;
	if (map_bank < 0 || !ChimZone_Alloc (&buffer_user, chim_world.buffer_bytes, CHIM_KIND_BUFFER, 0))
	{
		Fail ("no CHIM loading buffer");
		return;
	}
	ChimZone_Lock (buffer_user.data);
	chim_world.buffer = buffer_user.data;
	AW_SPIKE_BEGIN (index_t0);
	if (!ReadIndex ())
	{
		if (is_room)
			RefuseRoom (room_name, "its store index cannot be read");
		else
			Refuse (cx, cy, "its CHIM world (chim/world.cwi) cannot be read");
		return;
	}
	AW_SPIKE_END (AW_SP_CHIM_INDEX, index_t0, 0);
	if (is_room)
	{
		/* Loaded whole, now, under the loading plaque: no frame, terrain or ring. */
		if (!ChimRoom_Begin (room_name))
		{
			RefuseRoom (room_name, "its room record or models cannot be loaded");
			return;
		}
		hunk_mark = -1;
		Con_DPrintf ("CHIM %s: room %s from store %s, zone %ld KiB\n", CHIM_VERSION, room_name, store, (long)(size/1024));
		AW_SPIKE_END (AW_SP_CHIM_BEGIN, spike_t0, 0);
		return;
	}
	if (!ChimChunks_Begin (cx, cy))
	{
		Refuse (cx, cy, "the CHIM world has no valid pack for this frame");
		return;
	}
	/* The frame's far terrain (chim_far.c, low Hunk, given back with the
	 * map) before the frame world: if a later step fails, the map keeps it
	 * as its floor (H15; CHIM-GRAFT-FAIL-NO-FLOOR-35). */
	ChimFar_Begin (MapModel () ? MapModel ()->name : "", (long)host_parms.memsize - Hunk_LowMark () - Hunk_HighMark ()
		- (long)chim_reserve_kib.value*1024);
	/* The frame's whole-structure cut groups (chim_cuts.c, low Hunk, given
	 * back with the map) before any chunk is activated. */
	ChimCuts_Begin (MapModel () ? MapModel ()->name : "", (long)host_parms.memsize - Hunk_LowMark () - Hunk_HighMark ()
		- (long)chim_reserve_kib.value*1024);
	{
		/* Statics the frame map streams with their chunks (chim_statics.c). */
		char text[16];
		ChimStatics_Begin (WorldspawnKey (entities, "_chim_streamed_statics", text, sizeof(text)) ? atoi (text) : 0,
			chim_frame.window ? chim_frame.slot_entries : chim_frame.count);
	}
	/* The frame's terrain becomes the map's world (chim_graft.c). */
	if (!MapModel () || !ChimGraft_Begin (MapModel ()))
	{
		Fail ("no room for the CHIM frame world");
		return;
	}
	active = 1;
	Q_strcpy_bounded (frame_map, MapName (), sizeof(frame_map));
	hunk_mark = -1;
	{
		char edge[16];
		edge_closed = WorldspawnKey (entities, "_chim_edge", edge, sizeof(edge)) && !strcmp (edge, "closed");
		edge_said = -1e9;
	}
	if (chim_debug.value)
		Con_Printf ("CHIM: map frame %ld %ld: %ld chunks, %ld files, %ld models, %ld textures, zone %ld KiB\n",
			(long)cx, (long)cy, (long)chim_frame.count, (long)chim_world.files, (long)chim_world.models,
			(long)chim_world.textures, (long)(size/1024));
	Con_DPrintf ("CHIM %s: frame %ld %ld, zone %ld KiB\n", CHIM_VERSION, (long)cx, (long)cy, (long)(size/1024));
	AW_SPIKE_END (AW_SP_CHIM_BEGIN, spike_t0, 0);
}

/* ---------------------------------------------------------------- per frame */

/* CHIM's own work in this host frame, timed for dbg rcount ("cw"). */
static void Work (double started)
{
	if (work_framecount != host_framecount)
	{
		work_framecount = host_framecount;
		work_frame = 0;
	}
	work_frame += Sys_FloatTime () - started;
	if (work_frame > work_worst)
		work_worst = work_frame;
}

static void Tick (vec3_t origin)
{
	long budget;
	double started;
	if (!active || tick_frame == host_framecount)
		return;
	started = Sys_FloatTime ();
	tick_frame = host_framecount;
	/* Each frame reads its budget plus one unit (0: one unit a frame). */
	budget = (long)(chim_read_kib.value * 1024);
	{
		/* The first tick loads the whole ring before the player moves. */
		unsigned long reads = chim_world.reads;
		ChimChunks_Tick (origin, budget, !primed);
		primed = 1;
		Work (started);
		AW_SpikeAdd (AW_SP_TICK, Sys_FloatTime () - started, 0);
		/* Spare: the ring read nothing from the disk this frame. */
		ChimPrefetch_Step (origin, chim_world.reads == reads);
	}
}

/* A closed frame edge: the player walking at one of the frame's bounds (its
 * clip walls) is told the area beyond is unavailable, at most every 3 s. */
int Chim_EdgeReached (const vec3_t origin)
{
	float x0 = chim_frame.frame.low[0], y0 = chim_frame.frame.low[1], g = (float)chim_frame.frame.grain;
	float x1 = x0 + g*chim_frame.frame.nx, y1 = y0 + g*chim_frame.frame.ny;
	/* A window (type 1 crossings) has no edge of its own frame. */
	if (!active || !edge_closed || !chim_frame.count || chim_frame.window)
		return 0;
	return origin[0] < x0 + CHIM_EDGE_REACH || origin[0] > x1 - CHIM_EDGE_REACH ||
		origin[1] < y0 + CHIM_EDGE_REACH || origin[1] > y1 - CHIM_EDGE_REACH;
}

static void Edge (const vec3_t origin)
{
	double now;
	if (!sv.active || svs.maxclients != 1 || !svs.clients || !svs.clients[0].edict ||
		svs.clients[0].edict->v.movetype != MOVETYPE_WALK || !Chim_EdgeReached (origin))
		return;
	now = Sys_FloatTime ();
	if (now < edge_said + 3 && now >= edge_said)
		return;
	edge_said = now;
	AW_UISubtitle ("", CHIM_EDGE_MESSAGE, 3);
}

/* Server side, from the player's physics (aw_walk.c). */
static void Player (vec3_t origin)
{
	Tick (origin);
	Edge (origin);
}

/* Once the map has loaded (the player is placed): what it used beyond the
 * zone, and whether the Hunk kept chim_reserve_kib. Said when it did not,
 * with the zone that would have kept it; remembered for the next load of
 * this map in the session. */
static void CheckRest (void)
{
	int peak, rest, gap, reserve = (int)chim_reserve_kib.value * 1024, keep, alias;
	if (rest_checked || !active)
		return;
	rest_checked = 1;
	peak = AW_HeapLoadPeak ();
	/* The streamed alias statics load into Quake's cache later, from the
	 * same gap: counted in the rest the map needs after the zone (H15). */
	alias = (int)ChimStatics_AliasBytes ();
	rest = peak - zone_taken_at + alias;
	if (rest < 0)
		rest = 0;
	gap = host_parms.memsize - peak - alias;
	RestRemember (sv.name, rest);
	if (gap >= reserve)
		return;
	keep = (zone_bytes - (reserve - gap)) / 1024;
	Con_Printf ("CHIM: Hunk gap %ld bytes after loading, under chim_reserve_kib %ld: the map loads %ld bytes after the zone (stated %ld); a zone of %ld KiB keeps the gap (%s)\n",
		(long)gap, (long)chim_reserve_kib.value, (long)rest, (long)rest_stated, (long)(keep > 0 ? keep & ~15 : 0),
		chim_rest_measured.value >= 2 || (chim_rest_measured.value >= 1 && rest_stated > 0) ? "used on its next load" :
		"not used: the frame map states no figure; chim_rest_measured 2 uses it");
}

int Chim_HunkRest (int *stated, int *used, int *measured)
{
	*stated = rest_stated;
	*used = rest_used;
	*measured = RestMeasured (sv.name);
	return zone_bytes;
}

/* Server side, when the player is placed (aw_scene.c): the ring around the
 * arrival point is loaded and grafted before any clearance trace. */
static void Spawn (vec3_t origin)
{
	double started = Sys_FloatTime ();
	if (!active)
		return;
	CheckRest ();
	if (chim_debug.value)
		Con_Printf ("CHIM: prime at %ld %ld\n", (long)origin[0], (long)origin[1]);
	ChimChunks_Prime (origin, (long)chim_read_kib.value * 1024);
	AW_SpikeAdd (AW_SP_PRIME, Sys_FloatTime () - started, 0);
	if (chim_debug.value)
		Con_Printf ("CHIM: primed: %ld active, %ld loaded, %lu models, %lu textures, %lu KiB in %lu reads, %ld ms\n",
			(long)chim_frame.active, (long)chim_frame.loaded, chim_world.model_loads, chim_world.texture_loads,
			chim_world.bytes_read/1024, chim_world.reads, (long)((Sys_FloatTime () - started)*1000));
	primed = 1;
	tick_frame = host_framecount;
}

/* Server side, for each non-client edict (sv_phys.c). */
static int Frozen (edict_t *ent)
{
	return active && ChimChunks_Frozen (ent);
}

/* Server side (aw_ambient.c through aw_walk.c aw_chim_ground, CHIM-COLLISION-WALKS-67): does the collision hold the
 * ground at ORIGIN? The frame world carries the terrain of the grafted chunks only, those around the player (as
 * ChimChunks_Frozen reads them), so a resident's step farther out finds nothing under it. Always on a map that is no
 * CHIM frame (a room, a legacy map: all of its collision is loaded); never outside the frame's grid. */
static int Ground (const float *origin)
{
	int x, y, e;
	float g;
	if (!active || !chim_frame.count)
		return 1;
	g = (float)chim_frame.frame.grain;
	x = origin[0] < chim_frame.frame.low[0] ? -1 : (int)((origin[0] - chim_frame.frame.low[0]) / g);
	y = origin[1] < chim_frame.frame.low[1] ? -1 : (int)((origin[1] - chim_frame.frame.low[1]) / g);
	e = ChimChunks_CellEntry (x, y);
	return e >= 0 && chim_frame.entries[e].grafted;
}

/* Server side (aw_combat.c through aw_walk.c aw_chim_ground_span, CREATURE-HOSTILE-FLEES-67): the lowest and highest
 * ground of the chunk under ORIGIN, from the frame's chunk directory (its terrain's corners, and the water level where
 * water lies in it: tools/chim/terrain.py), loaded or not. 0 on a map that is no CHIM frame and outside the frame's
 * grid. One grid lookup, as Ground. */
static int GroundSpan (const float *origin, float *zmin, float *zmax)
{
	int x, y, e;
	float g;
	if (!active || !chim_frame.count)
		return 0;
	g = (float)chim_frame.frame.grain;
	x = origin[0] < chim_frame.frame.low[0] ? -1 : (int)((origin[0] - chim_frame.frame.low[0]) / g);
	y = origin[1] < chim_frame.frame.low[1] ? -1 : (int)((origin[1] - chim_frame.frame.low[1]) / g);
	e = ChimChunks_CellEntry (x, y);
	if (e < 0 || e >= chim_frame.count)
		return 0;
	*zmin = (float)chim_frame.entries[e].disk.zmin;
	*zmax = (float)chim_frame.entries[e].disk.zmax;
	return 1;
}

/* Client side, once per frame (aw_scenery.c AW_SceneryLink). */
static void Link (void)
{
	double started;
	if (ChimRoom_Active ())
	{
		ChimRoom_Link ();
		return;
	}
	if (!active)
		return;
	if (cls.signon == SIGNONS && cl.viewentity > 0 && cl.viewentity < MAX_EDICTS)
		Tick (cl_entities[cl.viewentity].origin);
	started = Sys_FloatTime ();
	ChimChunks_Link ();
	Work (started);
	AW_SpikeAdd (AW_SP_LINK, Sys_FloatTime () - started, 0);
}

/* The view distance CHIM's ring follows: the effective one (aw_fog.c), which
 * on a CHIM map is limited only by the world's own data (ViewReach). */
float Chim_ViewDistance (void)
{
	return (float)AW_DrawDistance ();
}

/* The farthest a CHIM map can be seen: the builder's visibility rows and
 * placement lists reach the ring of draw distance + hysteresis it was built
 * with (world.cwi settings), nothing beyond. 0 when no CHIM map runs. */
static int ViewReach (void)
{
	return active ? (int)(chim_frame.settings.draw_distance + chim_frame.settings.hysteresis) : 0;
}

static void Clip (vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, trace_t *best)
{
	if (active)
		ChimChunks_Clip (start, mins, maxs, end, best);
	else if (ChimRoom_Active ())
		ChimRoom_Clip (start, mins, maxs, end, best);
}

/* dbg hud: which placement a pin ray hit (aw_inspect.c). */
static int Pick (const float *start, const float *end, aw_chim_pick_t *out)
{
	return active && ChimChunks_Pick (start, end, out);
}

int Chim_Active (void)
{
	return active;
}

/* ---------------------------------------------------------------- towns */

/* A town of the town table runs as one CHIM frame map, maps/<town>-chim.chim
 * (or maps/<town>-chim.bsp from a builder run with --chim-frame-ext bsp; the
 * one resolver, aw_mappath.c, picks the file),
 * when that map exists: the region code (aw_region.c) then loads it instead
 * of the town's region maps and crosses no regions. Door links, sky, fog and
 * every other per-town table keep the town's name. Asked every frame, so the
 * answer for the last town asked is kept. */
static int TownFile (const char *town, char *path)
{
	FILE *f = NULL;
	char name[32];
	if (!town || !*town || strlen (town) > 24)
		return 0;
	sprintf (name, "%s-chim", town);
	AW_MapPath (name, path, MAX_QPATH+16);
	COM_FOpenFile (path, &f);
	if (!f)
		return 0;
	fclose (f);
	return 1;
}

#define TOWN_ASKED	4
static const char *TownMap (const char *town)
{
	/* The last few names asked (a town and its intro docks are both asked
	 * every frame), least recently asked replaced. */
	static char name[TOWN_ASKED][32], path[TOWN_ASKED][MAX_QPATH+16];
	static int found[TOWN_ASKED], stamp[TOWN_ASKED], clock;
	int i, slot = 0;
	if (!chim_towns.value || !town || !*town || strlen (town) > 24)
		return NULL;
	for (i=0 ; i<TOWN_ASKED ; i++)
		if (stamp[i] && !strcmp (name[i], town))
		{
			stamp[i] = ++clock;
			return found[i] ? path[i] : NULL;
		}
	for (i=1 ; i<TOWN_ASKED ; i++)
		if (stamp[i] < stamp[slot])
			slot = i;
	strcpy (name[slot], town);
	found[slot] = TownFile (town, path[slot]);
	stamp[slot] = ++clock;
	return found[slot] ? path[slot] : NULL;
}

/* One line per town of the town table: which mode its exterior loads in. */
static int TownReport (int print)
{
	char path[MAX_QPATH+16];
	int i, on = 0, has;
	for (i=0 ; i<AW_TOWN_COUNT ; i++)
	{
		has = available && TownFile (AW_Town(i)->name, path);
		on += has && chim_towns.value;
		if (print)
			Con_Printf ("  %-12s %s%s\n", AW_Town(i)->name,
				has && chim_towns.value ? "CHIM: " : "legacy",
				has && chim_towns.value ? path : !available ? " (no CHIM world)" :
				has ? " (chim_towns 0)" : " (no frame map)");
	}
	return on;
}

/* Original Morrowind coordinates of a local position on the active frame
 * (world = local x 4 + frame centre; the inverse of chim_tp). Used by the
 * debug HUD where no world directory carries the frame (a MiniWind disk). */
static int Source (const float *local, float *world)
{
	if (!active)
		return 0;
	world[0] = local[0] * 4 + chim_frame.frame.centre[0];
	world[1] = local[1] * 4 + chim_frame.frame.centre[1];
	world[2] = local[2] * 4;
	return 1;
}
/* The other way: original coordinates to this frame's map units. */
static int Local (const float *world, float *local)
{
	if (!active)
		return 0;
	local[0] = (world[0] - chim_frame.frame.centre[0]) * 0.25f;
	local[1] = (world[1] - chim_frame.frame.centre[1]) * 0.25f;
	local[2] = world[2] * 0.25f;
	return 1;
}

/* CHIM-FRAME-SOURCE-CONVERSION-59: the shared conversion's second half (aw_world.c AW_WorldToSource,
 * AW_SourceToWorld, AW_WorldContains ask these after the region table). They answer only for the frame map that is
 * loaded (frame_map, its name when the frame came up) and only for finite numbers, so a caller asking about another
 * map (aw_scene.c: a teleport's target map) or a stale name between two maps gets the region table's answer alone.
 * CHIM_FRAME_SOURCE 0 (compile switch, -DCHIM_FRAME_SOURCE=0): the hooks are not set, every caller gets the region
 * table alone (the method up to v0.0.59-dev2; kept for an A/B, no console variable: ENGINE-RESIDENT-REGISTRY-GROWTH-36). */
#ifndef CHIM_FRAME_SOURCE
#define CHIM_FRAME_SOURCE	1
#endif
static int FrameMap (const char *name, const float *v)
{
	return active && frame_map[0] && name && !strcmp (name, frame_map) &&
		isfinite (v[0]) && isfinite (v[1]) && isfinite (v[2]);
}
static int FrameSource (const char *name, const float *local, float *world)
{
	return FrameMap (name, local) && Source (local, world);
}
static int FrameLocal (const char *name, const float *world, float *local)
{
	return FrameMap (name, world) && Local (world, local);
}
/* Inside the frame's chunk grid (map units), less the region rows' 24-unit margin (aw_world.c AW_WorldContains). */
static int FrameContains (const char *name, const float *local)
{
	int k, n;
	if (!FrameMap (name, local) || chim_frame.frame.grain <= 0)
		return 0;
	for (k=0 ; k<2 ; k++)
	{
		n = k ? chim_frame.frame.ny : chim_frame.frame.nx;
		if (!(local[k] >= chim_frame.frame.low[k] + 24 &&
			local[k] < chim_frame.frame.low[k] + (float)n * chim_frame.frame.grain - 24))
			return 0;
	}
	return 1;
}

/* ---------------------------------------------------------------- teleport */

/* chim_tp X Y: original Morrowind global coordinates inside this frame
 * (local = (world - frame origin) x 0.25). The ring there is loaded and
 * grafted first, then the player's standing hull is dropped onto the ground
 * from the frame ceiling, as dbg tp places on the ground. */
static void Teleport (void)
{
	edict_t *p;
	vec3_t top, bottom;
	trace_t tr;
	float x, y, span;

	if (!active || Cmd_Argc () != 3 || !sv.active || svs.maxclients != 1 || !svs.clients ||
		!(p = svs.clients[0].edict))
	{
		Con_Printf ("On a CHIM map: chim_tp X Y (original Morrowind global coordinates)\n");
		return;
	}
	x = (Q_atof (Cmd_Argv (1)) - chim_frame.frame.centre[0]) * 0.25f;
	y = (Q_atof (Cmd_Argv (2)) - chim_frame.frame.centre[1]) * 0.25f;
	span = (float)chim_frame.frame.grain;
	if (!(x >= chim_frame.frame.low[0] && x < chim_frame.frame.low[0] + span*chim_frame.frame.nx &&
		y >= chim_frame.frame.low[1] && y < chim_frame.frame.low[1] + span*chim_frame.frame.ny))
	{
		Con_Printf ("chim_tp: outside this frame\n");
		return;
	}
	top[0] = bottom[0] = x;
	top[1] = bottom[1] = y;
	top[2] = 1024;
	bottom[2] = -1024;
	Spawn (top);
	tr = SV_Move (top, p->v.mins, p->v.maxs, bottom, MOVE_NOMONSTERS, p);
	if (tr.fraction >= 1 || tr.allsolid)
	{
		Con_Printf ("chim_tp: no ground at %ld %ld\n", (long)x, (long)y);
		return;
	}
	VectorCopy (tr.endpos, p->v.origin);
	p->v.origin[2] += 1;
	p->v.velocity[0] = p->v.velocity[1] = p->v.velocity[2] = 0;
	SV_LinkEdict (p, false);
	Con_Printf ("chim_tp: local %ld %ld %ld\n", (long)p->v.origin[0], (long)p->v.origin[1], (long)p->v.origin[2]);
}

/* ---------------------------------------------------------------- status */

#ifdef AMIGA
void AW_ZoneLine (int blocks);		/* zone.c */
#endif

/* "chim prefetch ...", "chim spikes MS / report", "chim zone [blocks]":
 * settings and reports without registered commands or cvars of their own
 * (tests/resident_registry_budget.json). 1 when handled. */
static int Subcommand (void)
{
	char *argv[4];
	int i, argc = Cmd_Argc () - 1;
	/* "chim actors ..." reads its own arguments (aw_actors.c), more than four for "chim actors ambient put"
	 * (AMBIENT-UNSTUCK-FLOOD-61) */
	if (argc > 4 && !strcmp (Cmd_Argv (1), "actors"))
	{
		extern void (*chim_actors_cmd)(void);
		if (chim_actors_cmd)
			chim_actors_cmd ();
		return 1;
	}
	if (argc < 1 || argc > 4)
		return 0;
	for (i=0 ; i<argc ; i++)
		argv[i] = Cmd_Argv (i + 1);
	if (!strcmp (argv[0], "prefetch"))
	{
		ChimPrefetch_Command (argc, argv);
		return 1;
	}
	if (!strcmp (argv[0], "spikes"))
	{
		if (argc == 2 && !strcmp (argv[1], "report"))
			AW_SpikeReport ();
		else if (argc == 2)
			AW_SpikeSet (atoi (argv[1]));
		else
			Con_Printf ("chim spikes MS (0: off; now %ld) / chim spikes report\n", (long)AW_SpikeThreshold ());
		return 1;
	}
	if (!strcmp (argv[0], "zone"))
	{
#ifdef AMIGA
		AW_ZoneLine (argc == 2 && !strcmp (argv[1], "blocks"));
#endif
		return 1;
	}
	/* "chim crossing [0|1]": the cell crossing method of the next map start
	 * (docs/chim/CELL_CROSSINGS.md): 0 (the default) type 0, a level change
	 * at every frame border; 1 type 1, the region frames around the player
	 * as one window (chim_chunks.c). Not saved: a stored setting never
	 * switches the method (weak point 12). */
	/* PROTOTYPE (branch v0.0.46-type1-stateful): "chim actors ...", the window's stateful actors (aw_actors.c). */
	if (!strcmp (argv[0], "actors"))
	{
		extern void (*chim_actors_cmd)(void);
		if (chim_actors_cmd)
			chim_actors_cmd ();
		return 1;
	}
	if (!strcmp (argv[0], "crossing"))
	{
		/* "chim crossing recentre [0|1]": the test setting that moves the
		 * session's origin at every streamed crossing (weak point 5). */
		if (argc == 3 && !strcmp (argv[1], "recentre") && (!strcmp (argv[2], "0") || !strcmp (argv[2], "1")))
		{
			ChimChunks_RecentreOn (atoi (argv[2]));
			Con_Printf ("chim crossing recentre %s\n", argv[2]);
		}
		else if (argc == 2 && (!strcmp (argv[1], "0") || !strcmp (argv[1], "1")))
		{
			ChimChunks_WindowOn (atoi (argv[1]));
			Con_Printf ("chim crossing %s: from the next map start\n", argv[1]);
		}
		else if (argc != 1)
			Con_Printf ("chim crossing [0|1] (0: a level change at every frame border; 1: one window of region frames); chim crossing recentre [0|1] (test: move the origin at every crossing)\n");
		ChimChunks_WindowReport ();
		return 1;
	}
	return 0;
}

/* aw_scene.c, on a CHIM map: the player passed into another frame's cell. 1:
 * the window holds that frame (type 1), the crossing streams; 2: the same,
 * and the test setting asks for a recentre (aw_scene.c moves the server's and
 * the client's positions, then calls Recentre). */
static int Cross (const float *origin, int *cx, int *cy)
{
	if (!active || !chim_frame.window || !ChimChunks_WindowCross (origin, cx, cy))
		return 0;
	return ChimChunks_RecentreOn (-1) ? 2 : 1;
}

/* A recentre to frame (cx, cy) by d (aw_scene.c): apply 0 checks that CHIM
 * moves by the same d (nothing is moved); apply 1 moves CHIM's own positions,
 * after the server's and the client's. */
static int Recentre (int cx, int cy, const float *d, int apply)
{
	float own[3];
	if (!active || !chim_frame.window || !ChimChunks_WindowOffset (cx, cy, own) || own[0] != d[0] || own[1] != d[1])
		return 0;
	return !apply || ChimChunks_WindowRecentre (cx, cy, own);
}

static void Status (void)
{
	chim_zone_stats_t s;
	if (Subcommand ())
		return;
	ChimRoom_Report ();
	ChimZone_Stats (&s);
	Con_Printf ("CHIM %s, reads world format %ld.%ld-%ld.%ld (this world: %ld.%ld): %s\n", CHIM_VERSION,
		(long)CHIM_FORMAT_MAJOR, (long)CHIM_FORMAT_MINOR_OLDEST, (long)CHIM_FORMAT_MAJOR, (long)CHIM_FORMAT_MINOR,
		(long)CHIM_FORMAT_MAJOR, (long)chim_world.minor, !available ? "no chim/world.cwi" : active ? "active" :
		failure[0] ? failure : "not used by this map");
	Con_Printf ("zone: %ld banks, %ld KiB used, %ld KiB free, largest free %ld KiB, %ld blocks, %ld locked\n",
		(long)s.banks, (long)(s.used_bytes/1024), (long)(s.free_bytes/1024), (long)(s.largest_free/1024),
		(long)s.blocks, (long)s.locked);
	MemoryLine ();
	/* What is free now (the room heap gate's measured model, tools/engine_limits.py MEASURED_ROOM) and what a room
	 * took beyond its zone (Chim_RoomGrow) */
	if (chim_fast_avail)
		Con_Printf ("Memory now: %lu KiB Fast RAM free, largest block %lu KiB; room took %lu KiB of Fast RAM and %ld KiB of the Hunk\n",
			chim_fast_avail (0)/1024, chim_fast_avail (1)/1024, room_size/1024, room_hunk_bytes/1024);
	Con_Printf ("models %ld (%ld KiB), textures %ld (%ld KiB), chunks %ld (%ld KiB), terrain %ld (%ld KiB)\n",
		(long)s.kind_blocks[CHIM_KIND_MODEL], (long)(s.kind_bytes[CHIM_KIND_MODEL]/1024),
		(long)s.kind_blocks[CHIM_KIND_TEXTURE], (long)(s.kind_bytes[CHIM_KIND_TEXTURE]/1024),
		(long)s.kind_blocks[CHIM_KIND_CHUNK], (long)(s.kind_bytes[CHIM_KIND_CHUNK]/1024),
		(long)s.kind_blocks[CHIM_KIND_TERRAIN], (long)(s.kind_bytes[CHIM_KIND_TERRAIN]/1024));
	Con_Printf ("loads: %lu models (%lu streamed), %lu textures, %lu chunks, %lu failed; %lu KiB in %lu reads, %lu opens\n",
		chim_world.model_loads, chim_world.streamed_models, chim_world.texture_loads, chim_world.chunk_loads,
		chim_world.failed_loads, chim_world.bytes_read/1024, chim_world.reads, chim_world.opens);
	if (aw_blockfile_count.disk || aw_blockfile_count.failed)
		Con_Printf ("packed files: %lu blocks unpacked, %lu as they are, %lu reads from kept blocks, %lu failed; %lu KiB of the disk made %lu KiB, %lu KiB asked for\n",
			aw_blockfile_count.unpacked, aw_blockfile_count.plain, aw_blockfile_count.kept, aw_blockfile_count.failed,
			aw_blockfile_count.disk/1024, aw_blockfile_count.made/1024, aw_blockfile_count.asked/1024);
	Con_Printf ("zone: %lu allocations, %lu evictions, %lu failures; prefetch held for room %lu times\n",
		s.allocations, s.evictions, s.failures, ChimChunks_PrefetchHeld ());
	ChimPrefetch_Report ();
	Con_Printf ("index: %s, reused on %lu map starts\n", index_resident ? "kept in spare Fast RAM across maps" :
		"read with each map", index_reused);
	if (active)
		Con_Printf ("Hunk: zone %ld KiB; the map loads %ld KiB after it (stated %ld KiB, measured on its last load %ld KiB); chim_reserve_kib %ld kept beside both\n",
			(long)(zone_bytes/1024), (long)(rest_used/1024), (long)(rest_stated/1024), (long)(RestMeasured (sv.name)/1024),
			(long)chim_reserve_kib.value);
	Con_Printf ("zone: %ld KiB locked (needed now: ring, frame world, buffers), most since the map started %ld KiB\n",
		(long)(s.locked_bytes/1024), (long)(ChimZone_LockedPeak (1, 0)/1024));
	{
		unsigned long band, ring, partial, zone_failed, data_failed;
		int last = 0;
		unsigned long failures = ChimZone_Failures (&last);
		ChimChunks_Pressure (&band, &ring, &partial, &zone_failed, &data_failed);
		Con_Printf ("zone: largest run without a lock %ld KiB; %lu failed requests, the last %ld bytes\n",
			(long)(ChimZone_LargestUnlocked ()/1024), failures, (long)last);
		{
			/* each failed request named (CHIM-ROOM-HEART-CHAMBER-LOAD-50): its kind and id (a model's store id, a
			 * static's row) and size, the last first */
			static const char *kinds[CHIM_KINDS] = {"", "chunk index", "loading buffer", "model", "chunk catalogue",
				"terrain", "texture", "frame world", "static", "prefetch"};
			int back, kind, size;
			unsigned id;
			for (back=0 ; ChimZone_Failed (back, &kind, &id, &size) ; back++)
				Con_Printf ("zone failed: %s %lu, %d bytes\n", kind > 0 && kind < CHIM_KINDS ? kinds[kind] : "block",
					(unsigned long)id, size);
		}
		Con_Printf ("full zone: chunk loads failed %lu for room, %lu for bad data; released %lu chunks past the active radius and %lu inside it, %lu releases refused as no help (chim_release %ld); %lu partial activations (chim_partial %ld)\n",
			zone_failed, data_failed, band, ring, chim_release_refused, (long)chim_release.value, partial, (long)chim_partial.value);
	}
	/* The engine's entity budgets, stated (the builder's checks read the same
	 * defines: tools/engine_limits.py): what this map uses of each. */
	Con_Printf ("limits: static entities %ld of %ld (MAX_STATIC_ENTITIES), edicts %ld of %ld (MAX_EDICTS), %ld entities drawn a frame (MAX_VISEDICTS)\n",
		(long)cl.num_statics, (long)MAX_STATIC_ENTITIES, (long)(sv.active ? sv.num_edicts : 0), (long)MAX_EDICTS,
		(long)MAX_VISEDICTS);
	Con_Printf ("limits: sign-on %ld of %ld bytes (MAX_MSGLEN), efrag links %ld in use, peak %ld, %ld allocated of %ld (AW_EFRAG_LIMIT)\n",
		(long)(sv.active ? sv.signon.cursize : 0), (long)MAX_MSGLEN, (long)aw_efrags_used, (long)aw_efrags_peak,
		(long)aw_efrags_capacity, (long)AW_EFRAG_LIMIT);
	ChimChunks_WindowReport ();
	Con_Printf ("towns (chim_towns %ld):\n", (long)chim_towns.value);
	TownReport (1);
	if (active)
	{
		int margin, ahead;
		unsigned long urgent;
		ChimChunks_Report ();
		ChimStatics_Report ();
		ChimGraft_Report ();
		Con_Printf ("ring: view %ld (aw_drawdistance %ld; this world's visibility data reaches %ld: draw %ld + hysteresis %ld)\n",
			(long)Chim_ViewDistance (), (long)aw_drawdistance.value, (long)ViewReach (),
			(long)chim_frame.settings.draw_distance, (long)chim_frame.settings.hysteresis);
		Con_Printf ("ring: active radius %ld%s, load radius %ld (prefetch %ld), look-ahead %ld, collision margin %ld\n",
			(long)ChimChunks_ActiveRadius (), chim_draw_distance.value > 0 ? " (chim_draw_distance)" : "",
			(long)ChimChunks_LoadRadius (),
			(long)(chim_prefetch.value >= 0 ? chim_prefetch.value : chim_frame.settings.prefetch_margin),
			(long)(chim_lookahead.value >= 0 ? chim_lookahead.value :
				chim_frame.settings.prefetch_margin * Chim_LookaheadScale ()),
			(long)chim_frame.settings.collision_margin);
		ChimChunks_Streaming (&margin, &urgent, &ahead);
		Con_Printf ("ring: nearest chunk without ground %ld units away (-1: none), %lu loads past the budget for the collision margin\n",
			(long)margin, urgent);
		Con_Printf ("budgets per frame: reads chim_read_kib %ld bytes + one unit, frame world chim_graft_kib %ld bytes + one chunk\n",
			(long)(chim_read_kib.value * 1024), (long)(chim_graft_kib.value * 1024));
		Con_Printf ("frame edge: %s\n", edge_closed ? "closed (\"" CHIM_EDGE_MESSAGE "\" at the bounds)" : "open");
		ChimFar_Report ();
		ChimCuts_Report ();
	}
}

/* ---------------------------------------------------------------- dbg rcount */

/* Appended to the rcount line once a second on a CHIM map (counts first,
 * integer output only):
 *   chim act/grafted/loaded chunks, pl linked/sent placements (last frame),
 *   fz actors frozen, rb rebuilds in the second and their total/longest us,
 *   pool frame world KiB, zone used/free KiB and evictions, rd KiB read and
 *   reads, opens of CHIM files. */
static unsigned long last_bytes, last_reads, last_opens, last_evictions;

/* Demo playback (cl_parse.c): the same frame world as a live game, started from
 * the client's map (no server); the client side then streams it as in play
 * (Link: the ring follows the view entity). Server-side parts (the arrival
 * prime, edge notices, collision) have nothing to do in a demo. */
extern void (*aw_demo_map_begin)(void);
static void DemoMap (void)
{
	if (!cl.worldmodel || !cl.worldmodel->entities)
		return;
	demo_map = 1;
	MapBegin (cl.worldmodel->entities);
	demo_map = 0;
}

static int RCount (char *out, int size, long frames)
{
	chim_zone_stats_t s;
	int rebuilds, pool, sent, one, placements, grafted = 0, i, adds, removes, repacks, margin, ahead;
	long total, worst, bytes;
	unsigned long urgent, urgent_loads;
	(void)frames;
	if (!active || size < 2)
		return 0;
	ChimZone_Stats (&s);
	ChimGraft_Interval (&rebuilds, &total, &worst, &pool);
	ChimGraft_Work (&adds, &removes, &repacks, &bytes, &urgent);
	ChimChunks_LastFrame (&sent, &one, &placements);
	ChimChunks_Streaming (&margin, &urgent_loads, &ahead);
	for (i=0 ; i<chim_frame.count ; i++)
		grafted += chim_frame.entries[i].grafted;
	/* rb: frame-world updates, their total/longest us; gr: chunks joined/
	 * left/repacks and the most KiB one update copied; cw: the longest
	 * frame of CHIM work (us); sm: the nearest chunk without ground (units,
	 * -1: none); ur: urgent joins/loads past the budgets so far. */
	snprintf (out, size, " | chim %ld/%ld/%ld pl %ld/%ld/%ld hid %ld fz %ld rb %ld %ld/%ld gr %ld/%ld/%ld %ld cw %ld sm %ld ur %lu/%lu pool %ld zone %ld/%ld zl %ld/%ld ev %lu rd %lu/%lu op %lu",
		(long)chim_frame.active, (long)grafted, (long)chim_frame.loaded,
		(long)placements, (long)sent, (long)one, (long)ChimChunks_Hidden (), (long)ChimChunks_FrozenLast (),
		(long)rebuilds, total, worst, (long)adds, (long)removes, (long)repacks, (long)((bytes + 1023)/1024),
		(long)(work_worst*1e6 + .5), (long)margin, urgent, urgent_loads, (long)(pool/1024),
		(long)(s.used_bytes/1024), (long)(s.free_bytes/1024), (long)(s.locked_bytes/1024),
		(long)(ChimZone_LockedPeak (0, 1)/1024), s.evictions - last_evictions,
		(chim_world.bytes_read - last_bytes)/1024, chim_world.reads - last_reads, chim_world.opens - last_opens);
	{
		/* far terrain: blocks drawn/of, triangles, pixels, worst us (chim_far.c) */
		int used = (int)strlen (out);
		if (used < size-1)
			ChimFar_RCount (out + used, size - used);
	}
	{
		/* ef: placements waiting for efrag room (last frame); nv: frames
		 * since the last line whose view leaf had no PVS row (H15). */
		static unsigned long last_novis;
		int used = (int)strlen (out), waiting;
		unsigned long capped, novis;
		ChimChunks_EfragCounts (&waiting, &capped, &novis);
		if (used < size-1)
			snprintf (out + used, size - used, " ef %ld nv %lu", (long)waiting, novis - last_novis);
		last_novis = novis;
	}
	work_worst = 0;
	last_bytes = chim_world.bytes_read;
	last_reads = chim_world.reads;
	last_opens = chim_world.opens;
	last_evictions = s.evictions;
	return 1;
}

/* The spike line's CHIM counters (aw_spike.c): bytes read, reads, models,
 * textures and chunks loaded, zone evictions, prefetch hits and bytes. */
static void SpikeCounts (unsigned long *out, int count)
{
	chim_zone_stats_t s;
	unsigned long v[AW_SPIKE_CHIM_COUNTS];
	int i;
	ChimZone_Stats (&s);
	v[0] = chim_world.bytes_read;
	v[1] = chim_world.reads;
	v[2] = chim_world.model_loads;
	v[3] = chim_world.texture_loads;
	v[4] = chim_world.chunk_loads;
	v[5] = s.evictions;
	v[6] = chim_world.prefetch_hits;
	v[7] = chim_world.prefetch_bytes;
	for (i=0 ; i<count && i<AW_SPIKE_CHIM_COUNTS ; i++)
		out[i] = v[i];
}

/* ---------------------------------------------------------------- start-up */

#ifdef AMIGA
static void FreeCache (void)
{
	if (cache_memory)
		FreeMem (cache_memory, (ULONG)cache_bytes);
	cache_memory = NULL;
}
#endif

/* Extra Fast RAM for the caches role, only when asked for; never Chip RAM,
 * never the core heap. AvailMem is advisory, the allocation is checked. */
static void CacheBank (void)
{
	int p = COM_CheckParm ("-chimcache");
	cache_manual = p != 0;
	if (!p || p >= com_argc-1)
		return;
	cache_bytes = (long)Q_atoi (com_argv[p+1]) * 1024;
	if (cache_bytes < 256*1024)
		return;
	AW_FastReleaseAll ("-chimcache");
#ifdef AMIGA
	if ((long)AvailMem (MEMF_FAST|MEMF_LARGEST) < cache_bytes + 512*1024)
	{
		Con_Printf ("CHIM: -chimcache %ld KiB not available, using the standard budget\n", cache_bytes/1024);
		return;
	}
	cache_memory = AllocMem ((ULONG)cache_bytes, MEMF_FAST|MEMF_PUBLIC);
	if (cache_memory)
		atexit (FreeCache);
#else
	cache_memory = AW_TryMalloc ((size_t)cache_bytes);
#endif
	if (cache_memory)
		cache_bank = ChimZone_AddBank (cache_memory, (int)cache_bytes, 1);
}

/* ------------------------------------------------- automatic extra memory */

#ifdef AMIGA
#ifndef MEMF_TOTAL
#define MEMF_TOTAL	(1L<<19)
#endif
static unsigned long FastAvail (int which)
{
	return AvailMem (MEMF_FAST | (which == 2 ? MEMF_TOTAL : which ? MEMF_LARGEST : 0));
}
static void *FastAlloc (unsigned long bytes)
{
	return AllocMem ((ULONG)bytes, MEMF_FAST|MEMF_PUBLIC);
}
static void FastFree (void *memory, unsigned long bytes)
{
	FreeMem (memory, (ULONG)bytes);
}
#endif

/* drop: take the banks out of the zone first (they must hold nothing
 * locked: the notice's key and a failed start); 0 at exit and before the
 * zone is reset. */
static void FreeAuto (int drop)
{
	int i;
	for (i=0 ; i<auto_count ; i++)
	{
		if (drop && auto_banks[i] >= 0)
			ChimZone_DropBank (auto_banks[i]);
		if (auto_memory[i] && chim_fast_free)
			chim_fast_free (auto_memory[i], auto_size[i]);
		auto_memory[i] = NULL;
		auto_banks[i] = -1;
	}
	auto_count = 0;
	auto_bytes = 0;
}

static void AtExitAuto (void)
{
	FreeAuto (0);
}

int Chim_LookaheadScale (void)
{
	return ChimZone_AutoLookahead (auto_bytes);
}

/* One line for the console and the log, on every start (and in "chim"). */
static void MemoryLine (void)
{
	if (auto_count)
		Con_Printf ("Memory: %lu MiB Fast RAM free of %lu MiB; CHIM cache %lu MiB in %ld bank%s (automatic); look-ahead x%ld\n",
			memory_free/CHIM_AUTO_MIB, memory_total/CHIM_AUTO_MIB, auto_bytes/CHIM_AUTO_MIB,
			(long)auto_count, auto_count == 1 ? "" : "s", (long)Chim_LookaheadScale ());
	else if (cache_bank >= 0)
		Con_Printf ("Memory: %lu MiB Fast RAM free of %lu MiB; CHIM cache %ld MiB (-chimcache)\n",
			memory_free/CHIM_AUTO_MIB, memory_total/CHIM_AUTO_MIB, (long)(cache_bytes/1048576L));
	else
		Con_Printf ("Memory: %lu MiB Fast RAM free of %lu MiB; CHIM cache off (%s)\n",
			memory_free/CHIM_AUTO_MIB, memory_total/CHIM_AUTO_MIB, memory_state);
}

/* At start-up, after config.cfg (aw_startup, aw_movie.c): the free Fast RAM
 * beyond the margin becomes CHIM cache banks, largest block first, one bank
 * per step until the budget or the blocks run out. A failed allocation gives
 * back what was taken: the start plays on the baseline. Once per start. */
static void Chim_MemoryStart (void)
{
	unsigned long budget, largest, size;
	int i, bank;

	if (memory_decided)
		return;
	memory_decided = 1;
#ifdef AMIGA
	if (!chim_fast_avail)
	{
		chim_fast_avail = FastAvail;
		chim_fast_alloc = FastAlloc;
		chim_fast_free = FastFree;
	}
#endif
	if (available && !cache_manual && aw_autoram.value)
		AW_FastReleaseAll ("the CHIM cache banks");	/* before the free Fast RAM is measured */
	memory_free = chim_fast_avail ? chim_fast_avail (0) : 0;
#ifdef AMIGA
	/* The surface cache's bytes past its size before v0.0.57 (RENDER-SURFCACHE-THRASH-32, vid_amiga.c) come out of
	 * the margin left to the system, not out of the CHIM cache: measured at 32 MB Fast, counting them here made the
	 * cache 7 MiB -> 5 MiB and the gate's boot smoke saw the zone full. The margin keeps its 2 MiB floor. */
	{
		extern int aw_surfcache_extra;
		if (memory_free && aw_surfcache_extra > 0
		    && ChimZone_AutoMargin (chim_fast_avail (2)) >= CHIM_AUTO_FLOOR + (unsigned long)aw_surfcache_extra)
			memory_free += (unsigned long)aw_surfcache_extra;
	}
#endif
	memory_total = chim_fast_avail ? chim_fast_avail (2) : 0;
	if (memory_total < memory_free)
		memory_total = memory_free;
	budget = ChimZone_AutoBudget (memory_free, memory_total);
	if (!available)
		memory_state = "no CHIM world";
	else if (cache_manual)
		memory_state = "-chimcache given";
	else if (!aw_autoram.value)
		memory_state = "turned off: aw_autoram 0, Options > Video > Extra RAM";
	else if (!chim_fast_avail || !chim_fast_alloc)
		memory_state = "no Fast RAM query";
	else
	{
		memory_state = "not enough extra Fast RAM, standard memory";
		for (i=0 ; i<AUTO_BANKS ; i++)
		{
			largest = chim_fast_avail (1);
			size = ChimZone_AutoStep (largest, &budget, i == 0);
			if (!size)
				break;
			auto_memory[i] = chim_fast_alloc (size);
			auto_size[i] = size;
			auto_banks[i] = -1;
			auto_count = i + 1;
			bank = auto_memory[i] ? ChimZone_AddBank (auto_memory[i], (int)size, 1) : -1;
			if (bank < 0)
			{
				Con_Printf ("Memory: %lu MiB of extra Fast RAM could not be taken; playing on the standard memory\n",
					size/CHIM_AUTO_MIB);
				FreeAuto (1);
				memory_state = "allocation failed, standard memory";
				break;
			}
			auto_banks[i] = bank;
			auto_bytes += size;
		}
		if (auto_count)
		{
			static int atexit_done;
			if (!atexit_done)
				atexit (AtExitAuto);
			atexit_done = 1;
			memory_notice = 1;
		}
	}
	MemoryLine ();
}

/* The notice's key (aw_movie.c): this start on the standard memory. Only
 * while no CHIM map has used the banks; afterwards they stay. */
static int Chim_MemorySkip (void)
{
	int i;
	memory_notice = 0;
	if (!auto_count)
		return 0;
	for (i=0 ; i<auto_count ; i++)
		if (ChimZone_BankUsed (auto_banks[i]))
		{
			Con_Printf ("Memory: the extra Fast RAM is in use; it stays for this start\n");
			return 0;
		}
	FreeAuto (1);
	memory_state = "skipped for this start";
	MemoryLine ();
	return 1;
}

/* The startup notice's two lines while it applies (aw_movie.c draws them). */
static int Chim_MemoryNotice (char *first, char *second, int size)
{
	if (!memory_notice || !auto_count || size < 48)
		return 0;
	snprintf (first, size, "Extra Fast RAM: %lu MiB free", memory_free/CHIM_AUTO_MIB);
	snprintf (second, size, "%lu MiB for CHIM caches. M: not now", auto_bytes/CHIM_AUTO_MIB);
	return 1;
}

static void Chim_MemoryNoticeDone (void)
{
	memory_notice = 0;
}

static int Memory (int op, char *first, char *second, int size)
{
	switch (op)
	{
	case 0: Chim_MemoryStart (); return 1;
	case 1: return first && second ? Chim_MemoryNotice (first, second, size) : 0;
	case 2: return Chim_MemorySkip ();
	/* 4: the CHIM cache this start took, KiB (automatic banks or -chimcache); -1 before it is decided
	 * (aw_scene.c: a room marked for 32 MB counts on it, CHIM-AUTO-BANK-CLIFF-51) */
	case 4:
		if (!memory_decided && cache_bank < 0)
			return -1;
		return (int)((auto_count ? auto_bytes : cache_bank >= 0 ? (unsigned long)cache_bytes : 0) / 1024);
	default: Chim_MemoryNoticeDone (); return 1;
	}
}

void Chim_Init (void)
{
	FILE *f = NULL;

	Cvar_RegisterVariable (&chim_zone_kib);
	Cvar_RegisterVariable (&aw_tree_crowns);
	Cvar_RegisterVariable (&chim_reserve_kib);
	Cvar_RegisterVariable (&chim_rest_measured);
	Cvar_RegisterVariable (&aw_vivec_arena_pit_type);
	Cvar_RegisterVariable (&chim_read_kib);
	Cvar_RegisterVariable (&chim_buffer_kib);
	Cvar_RegisterVariable (&chim_open_examine_kib);
	Cvar_RegisterVariable (&chim_room_handles);
	Cvar_RegisterVariable (&chim_debug);
	Cvar_RegisterVariable (&chim_towns);
	Cvar_RegisterVariable (&chim_pool_kib);
	Cvar_RegisterVariable (&chim_draw_distance);
	Cvar_RegisterVariable (&chim_prefetch);
	Cvar_RegisterVariable (&chim_prefetch_room);
	Cvar_RegisterVariable (&chim_graft_mode);
	Cvar_RegisterVariable (&chim_graft_trim);
	Cvar_RegisterVariable (&chim_graft_kib);
	Cvar_RegisterVariable (&chim_lookahead);
	Cvar_RegisterVariable (&chim_zone_ends);
	Cvar_RegisterVariable (&chim_release);
	Cvar_RegisterVariable (&chim_partial);
	Cvar_RegisterVariable (&aw_autoram);
	FreeAuto (0);		/* a second start-up (native tests): the zone is reset below */
	AtExitRoom ();
	room_size = 0;
	room_bank = room_hunk_bank = room_play_bank = -1;
	room_hunk_bytes = 0;
	memory_decided = memory_notice = cache_manual = 0;
	cache_bank = -1;	/* CacheBank sets it again (the zone is reset below) */
	memory_state = "not measured";
	aw_chim_memory = Memory;		/* every start says its memory line, CHIM world or not */
	aw_brush_stream_read = StreamRead;
	ChimFar_Init ();
	Cmd_AddCommand ("chim", Status);
	Cmd_AddCommand ("chim_tp", Teleport);
	ChimZone_Reset ();
	index_resident = 0;
	index_user.data = NULL;
	ChimPrefetch_Init ();
	ChimModels_Init ();
	ChimChunks_Init ();
	COM_FOpenFile (CHIM_INDEX_NAME, &f);
	if (!f)
		return;		/* legacy data: no hook is set, nothing changes */
	fclose (f);
	available = 1;
	aw_chim_world = 1;		/* the map path resolver may now pick .chim frame maps */
	CacheBank ();
	aw_chim_map_begin = MapBegin;
	aw_chim_map_store_built = MapStoreBuilt;	/* the unbuilt-target guard of doors and travel */
	aw_demo_map_begin = DemoMap;
	aw_chim_map_end = MapEnd;
	aw_chim_link = Link;
	aw_chim_clip = Clip;
	aw_chim_pick = Pick;
	aw_chim_player = Player;
	aw_chim_spawn = Spawn;
	aw_chim_frozen = Frozen;
	aw_chim_ground = Ground;
	aw_chim_ground_span = GroundSpan;
	aw_chim_rcount = RCount;
	aw_chim_town_map = TownMap;
	aw_chim_entity = ChimStatics_Capture;
	aw_chim_source = Source;
#if CHIM_FRAME_SOURCE
	aw_world_chim_source = FrameSource;
	aw_world_chim_local = FrameLocal;
	aw_world_chim_contains = FrameContains;
#endif
	aw_chim_cross = Cross;
	aw_chim_recentre = Recentre;
#ifdef AMIGA
	chim_story_hidden = AW_OpeningStoryHidden;		/* aw_opening.c */
	chim_hinged_door = AW_HingedDoorPlacement;		/* aw_hinged_door.c */
	chim_hinged_recentre = AW_HingedDoorRecentre;
#endif
	aw_chim_door_yaw = ChimChunks_DoorYaw;
	aw_chim_door_clip = ChimChunks_DoorClip;
	aw_chim_door_model = ChimChunks_DoorModel;	/* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74 */
	aw_chim_place_shift = ChimMovers_Shift;		/* chim_room.c, WORLD-BUTTONS-62 */
	aw_chim_place_turn = ChimMovers_Turn;	aw_chim_view_reach = ViewReach;
	aw_chim_place_origin = ChimMovers_Origin;	/* WORLD-BUTTONS-62 round two: the console's GetPos */
#ifdef AMIGA
	aw_chim_spike_counts = SpikeCounts;
#endif
	ChimFar_Hook ();
	Con_Printf ("CHIM %s: %ld of %ld towns on CHIM (\"chim\" lists them)\n", CHIM_VERSION,
		(long)TownReport (0), (long)AW_TOWN_COUNT);
}
