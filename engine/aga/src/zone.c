/*
Copyright (C) 1996-1997 Id Software, Inc.

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation; either version 2
of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

See the GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program; if not, write to the Free Software
Foundation, Inc., 59 Temple Place - Suite 330, Boston, MA  02111-1307, USA.

*/
// Z_zone.c

#include "quakedef.h"
#include "aw_log.h"
#ifdef AMIGA
#include <proto/exec.h>
#include <exec/memory.h>
#include "amiwind_version.h"
#define AW_HEAP_VERSION AMIWIND_VERSION
#define AW_HEAP_OS_METRICS 1
#else
#define AW_HEAP_VERSION "host-fixture"
#define AW_HEAP_OS_METRICS 0
#endif

static void AW_HeapAuditFailed(const char *,int,int);
/* SCENE-LOAD-FAIL-FALLBACK-67: an allocation that fails (the arena, the block's name, bytes needed and free) is told
 * here before the game stops. aw_loadfail.c sets it: during a map load it ends that load (Host_Error: the half-loaded
 * map is dropped and the way back runs); otherwise it returns and the allocator stops the game as before. Every
 * allocator checks before it changes anything, so leaving from here leaves the zone, the hunk and the cache whole.
 * NULL in the host fixtures. The Quake III Arena idea: a failed hunk allocation there ends the level (ERR_DROP), not
 * the program. */
void (*aw_alloc_failed)(const char *arena,const char *name,long need,long have);
int aw_hunk_fail_test;   /* the next Hunk_AllocName fails (dbg loadfail N memory) */
/* The same for every other fatal error (Sys_Error): the heap audit's fatal-exit phase below is the first step of the
 * fatal path outside sys_amiga.c (right after the input guard leaves; tests/aga_crash_report_test.c keeps that order),
 * and sys_amiga.c stays as it is because the converted world's build keys read it whole. aw_loadfail.c sets it: a map
 * whose decode stopped (model.c AW_MapFailure) ends that load; anything else returns and the game stops as before. */
void (*aw_fatal_hook)(void);

#define	DYNAMIC_SIZE	0xc000

#define	ZONEID	0x1d4a11
#define MINFRAGMENT	64

typedef struct memblock_s
{
	int		size;           // including the header and possibly tiny fragments
	int     tag;            // a tag of 0 is a free block
	int     id;		// should be ZONEID
	struct memblock_s       *next, *prev;
	int		pad;			// pad to 64 bit boundary
} memblock_t;

typedef struct
{
	int		size;		// total bytes malloced, including header
	memblock_t	blocklist;		// start / end cap for linked list
	memblock_t	*rover;
} memzone_t;

void Cache_FreeLow (int new_low_hunk);
void Cache_FreeHigh (int new_high_hunk);


/*
==============================================================================

						ZONE MEMORY ALLOCATION

There is never any space between memblocks, and there will never be two
contiguous free memblocks.

The rover can be left pointing at a non-empty block

The zone calls are pretty much only used for small strings and structures,
all big things are allocated on the hunk.
==============================================================================
*/

memzone_t	*mainzone;

void Z_ClearZone (memzone_t *zone, int size);


/*
========================
Z_ClearZone
========================
*/
void Z_ClearZone (memzone_t *zone, int size)
{
	memblock_t	*block;

// set the entire zone to one free block

	zone->blocklist.next = zone->blocklist.prev = block =
		(memblock_t *)( (byte *)zone + sizeof(memzone_t) );
	zone->blocklist.tag = 1;	// in use block
	zone->blocklist.id = 0;
	zone->blocklist.size = 0;
	zone->rover = block;

	block->prev = block->next = &zone->blocklist;
	block->tag = 0;			// free block
	block->id = ZONEID;
	block->size = size - sizeof(memzone_t);
}


/*
========================
Z_Free
========================
*/
void Z_Free (void *ptr)
{
	memblock_t	*block, *other;

	if (!ptr)
		Sys_Error ("Z_Free: NULL pointer");

	block = (memblock_t *) ( (byte *)ptr - sizeof(memblock_t));
	if (block->id != ZONEID)
		Sys_Error ("Z_Free: freed a pointer without ZONEID");
	if (block->tag == 0)
		Sys_Error ("Z_Free: freed a freed pointer");

	block->tag = 0;		// mark as free

	other = block->prev;
	if (!other->tag)
	{	// merge with previous free block
		other->size += block->size;
		other->next = block->next;
		other->next->prev = other;
		if (block == mainzone->rover)
			mainzone->rover = other;
		block = other;
	}

	other = block->next;
	if (!other->tag)
	{	// merge the next free block onto the end
		block->size += other->size;
		block->next = other->next;
		block->next->prev = block;
		if (other == mainzone->rover)
			mainzone->rover = block;
	}
}


/*
========================
Z_Malloc
========================
*/
void *Z_Malloc (int size)
{
	void	*buf;

Z_CheckHeap ();	// DEBUG
	buf = Z_TagMalloc (size, 1);
	if (!buf) {
        memblock_t *block;int largest=0,available;
        for(block=mainzone->blocklist.next;block!=&mainzone->blocklist;block=block->next){
            if(!block->tag && block->size>largest)largest=block->size;
        }
        available=largest-(int)sizeof(memblock_t)-4;if(available<0)available=0;
        AW_HeapAuditFailed("zone",size,available);
        if(aw_alloc_failed)aw_alloc_failed("zone","zone",size,available);   /* a map load: ends the load, not the game */
		Sys_Error ("Z_Malloc: failed on allocation of %i bytes",size);
    }
	Q_memset (buf, 0, size);

	return buf;
}

void *Z_TagMalloc (int size, int tag)
{
	int		extra;
	memblock_t	*start, *rover, *new, *base;

	if (!tag)
		Sys_Error ("Z_TagMalloc: tried to use a 0 tag");

//
// scan through the block list looking for the first free block
// of sufficient size
//
	size += sizeof(memblock_t);	// account for size of block header
	size += 4;					// space for memory trash tester
	size = (size + 7) & ~7;		// align to 8-byte boundary

	base = rover = mainzone->rover;
	start = base->prev;

	do
	{
		if (rover == start)	// scaned all the way around the list
			return NULL;
		if (rover->tag)
			base = rover = rover->next;
		else
			rover = rover->next;
	} while (base->tag || base->size < size);

//
// found a block big enough
//
	extra = base->size - size;
	if (extra >  MINFRAGMENT)
	{	// there will be a free fragment after the allocated block
		new = (memblock_t *) ((byte *)base + size );
		new->size = extra;
		new->tag = 0;			// free block
		new->prev = base;
		new->id = ZONEID;
		new->next = base->next;
		new->next->prev = new;
		base->next = new;
		base->size = size;
	}

	base->tag = tag;				// no longer a free block

	mainzone->rover = base->next;	// next allocation will start looking here

	base->id = ZONEID;

// marker for memory trash testing
	*(int *)((byte *)base + base->size - 4) = ZONEID;

	return (void *) ((byte *)base + sizeof(memblock_t));
}


/*
========================
Z_Print
========================
*/
void Z_Print (memzone_t *zone)
{
	memblock_t	*block;

	Con_Printf ("zone size: %i  location: %p\n",mainzone->size,mainzone);

	for (block = zone->blocklist.next ; ; block = block->next)
	{
		Con_Printf ("block:%p    size:%7i    tag:%3i\n",
			block, block->size, block->tag);

		if (block->next == &zone->blocklist)
			break;			// all blocks have been hit
		if ( (byte *)block + block->size != (byte *)block->next)
			Con_Printf ("ERROR: block size does not touch the next block\n");
		if ( block->next->prev != block)
			Con_Printf ("ERROR: next block doesn't have proper back link\n");
		if (!block->tag && !block->next->tag)
			Con_Printf ("ERROR: two consecutive free blocks\n");
	}
}


/*
========================
Z_CheckHeap
========================
*/
void Z_CheckHeap (void)
{
	memblock_t	*block;

	for (block = mainzone->blocklist.next ; ; block = block->next)
	{
		if (block->next == &mainzone->blocklist)
			break;			// all blocks have been hit
		if ( (byte *)block + block->size != (byte *)block->next)
			Sys_Error ("Z_CheckHeap: block size does not touch the next block\n");
		if ( block->next->prev != block)
			Sys_Error ("Z_CheckHeap: next block doesn't have proper back link\n");
		if (!block->tag && !block->next->tag)
			Sys_Error ("Z_CheckHeap: two consecutive free blocks\n");
	}
}

//============================================================================

#define	HUNK_SENTINAL	0x1df001ed

typedef struct
{
	int		sentinal;
	int		size;		// including sizeof(hunk_t), -1 = not allocated
	char	name[8];
} hunk_t;

byte	*hunk_base;
int		hunk_size;

int		hunk_low_used;
int		hunk_high_used;

/* Event-driven diagnostics: no per-frame scan or write. Cache counters describe
 * logical allocations; moving a cache block does not create another live asset. */
static int aw_heap_load_peak,aw_heap_largest_request;
static int aw_cache_bytes,aw_cache_peak,aw_cache_largest_request;
static unsigned long aw_cache_evictions,aw_cache_moves,aw_heap_transition;
/* MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75: the same blocks as aw_cache_evictions (thrown out for room: the LRU's
 * victims in Cache_Alloc, and a block a growing hunk found no place to move to), counted from the start and never
 * reset (aw_cache_evictions starts again at every map load, for heap-audit.log): dbg rcount's "mc" field shows its
 * change over the line's second, beside the alias models read from their files (model.c aw_alias_reads). */
unsigned long aw_cache_evicted;
static int aw_cache_preserve_free;
static char aw_heap_scene[MAX_QPATH]="startup",aw_heap_phase[32]="startup";
static char aw_heap_peak_label[32]="baseline",aw_heap_failed_arena[16]="none";
static int aw_heap_failed_request,aw_heap_failed_available;
static void AW_HeapAuditPeak(void);
/* The Hunk's load peak since the map started (bytes, low + high): CHIM's
 * whole-map check (chim_world.c) reads it after the map has loaded. */
int AW_HeapLoadPeak(void) {AW_HeapAuditPeak();return aw_heap_load_peak;}
static void AW_HeapAuditPeak(void) {
    int used=hunk_low_used+hunk_high_used;
    if(used>aw_heap_load_peak)aw_heap_load_peak=used;
}
static void AW_HeapAuditAllocated(int bytes,const char *name) {
    int previous=aw_heap_load_peak;
    if(bytes>aw_heap_largest_request)aw_heap_largest_request=bytes;
    AW_HeapAuditPeak();
    if(aw_heap_load_peak>previous){strncpy(aw_heap_peak_label,name?name:"unknown",31);aw_heap_peak_label[31]=0;}
}
static void AW_HeapAuditFailed(const char *arena,int request,int available) {
    strncpy(aw_heap_failed_arena,arena,15);aw_heap_failed_arena[15]=0;
    aw_heap_failed_request=request;aw_heap_failed_available=available;
}
void AW_HeapAuditBegin(void) {
    aw_heap_transition++;aw_heap_load_peak=hunk_low_used+hunk_high_used;
    aw_heap_largest_request=aw_cache_largest_request=0;aw_cache_peak=aw_cache_bytes;
    aw_cache_evictions=aw_cache_moves=0;
    strcpy(aw_heap_peak_label,"baseline");strcpy(aw_heap_failed_arena,"none");
    aw_heap_failed_request=aw_heap_failed_available=0;
}
void AW_HeapAuditPhase(const char *scene,const char *phase) {
    memblock_t *block;int used,clearance,peak_clearance,zone_free=0,zone_largest=0;
    char previous_phase[32];
    unsigned long fast_free=0,fast_largest=0,chip_free=0,chip_largest=0;
    if(aw_fatal_hook && phase && !strcmp(phase,"fatal-exit"))aw_fatal_hook();   /* SCENE-LOAD-FAIL-FALLBACK-67 */
    if(!hunk_base || hunk_size<=0)return;
    strcpy(previous_phase,aw_heap_phase);
    if(scene && *scene){strncpy(aw_heap_scene,scene,sizeof(aw_heap_scene)-1);aw_heap_scene[sizeof(aw_heap_scene)-1]=0;}
    if(phase && *phase){strncpy(aw_heap_phase,phase,sizeof(aw_heap_phase)-1);aw_heap_phase[sizeof(aw_heap_phase)-1]=0;}
    used=hunk_low_used+hunk_high_used;clearance=hunk_size-used;
    AW_HeapAuditPeak();peak_clearance=hunk_size-aw_heap_load_peak;
    if(mainzone){
        for(block=mainzone->blocklist.next;block!=&mainzone->blocklist;block=block->next){
            if(!block->tag){zone_free+=block->size;if(block->size>zone_largest)zone_largest=block->size;}
        }
    }
#ifdef AMIGA
    fast_free=AvailMem(MEMF_FAST);fast_largest=AvailMem(MEMF_FAST|MEMF_LARGEST);
    chip_free=AvailMem(MEMF_CHIP);chip_largest=AvailMem(MEMF_CHIP|MEMF_LARGEST);
#endif
    Con_Printf("Heap %s %s: low %ld high %ld peak %ld / %ld, gap %ld peak gap %ld; cache %ld peak %ld, zone largest %ld\n",
        aw_heap_scene,aw_heap_phase,(long)hunk_low_used,(long)hunk_high_used,
        (long)aw_heap_load_peak,(long)hunk_size,(long)clearance,(long)peak_clearance,
        (long)aw_cache_bytes,(long)aw_cache_peak,(long)zone_largest);
    if(peak_clearance<2097152)Con_Printf("WARNING: hunk-gap safety below 2 MiB. Region requires memory review.\n");
    /* CHIM-SEYDA-BALMORA-LOAD-HANG-43 (E6): the memory line after every load and at Scene ready, Fast and Chip RAM
     * outside the hunk included, so growth from load to load names itself (four AvailMem calls a load, none a frame) */
    if(!strcmp(aw_heap_phase,"after-actors") || !strcmp(aw_heap_phase,"scene-ready") || !strcmp(aw_heap_phase,"after-restore"))
        Con_Printf("Mem %s %s: hunk low %ld high %ld; zone largest %d free %d; cache %ld peak %ld; fast %lu largest %lu; chip %lu largest %lu\n",
            aw_heap_scene,aw_heap_phase,(long)hunk_low_used,(long)hunk_high_used,zone_largest,zone_free,
            (long)aw_cache_bytes,(long)aw_cache_peak,fast_free,fast_largest,chip_free,chip_largest);
#ifdef AMIGA
    {extern void AW_LoadTraceStage(const char *,int);extern int AW_LoadTraceCvar(void);
     AW_LoadTraceStage(aw_heap_phase,AW_LoadTraceCvar());}   /* the load trace's stage (aw_loadtrace.c) */
#endif
    /* heap-audit.log: in memory unless aw_logs_live (aw_log.c); a fatal exit writes it
     * after the crash report (BOOT-VOLUME-NOT-VALIDATED-33). */
    {
        AW_LogPrintf(AW_LOG_HEAP,"format=AWH1 transition=%lu scene=%s phase=%s previous_phase=%s version=%s budget=%d low=%d high=%d used=%d load_peak=%d clearance=%d peak_clearance=%d peak_label=%s largest_hunk_request=%d cache_bytes=%d cache_peak=%d largest_cache_request=%d cache_evictions=%lu cache_moves=%lu zone_free=%d zone_largest=%d os_metrics=%d fast_free=%lu fast_largest=%lu chip_free=%lu chip_largest=%lu failed_arena=%s failed_request=%d failed_available=%d safety=2097152 status=%s\n",
            aw_heap_transition,aw_heap_scene,aw_heap_phase,previous_phase,AW_HEAP_VERSION,hunk_size,hunk_low_used,hunk_high_used,
            used,aw_heap_load_peak,clearance,peak_clearance,aw_heap_peak_label,aw_heap_largest_request,
            aw_cache_bytes,aw_cache_peak,aw_cache_largest_request,aw_cache_evictions,aw_cache_moves,
            zone_free,zone_largest,AW_HEAP_OS_METRICS,fast_free,fast_largest,chip_free,chip_largest,
            aw_heap_failed_arena,aw_heap_failed_request,aw_heap_failed_available,
            peak_clearance<2097152?"LOW_HEADROOM":"HUNK_GAP_CLEAR");
    }
}
void AW_HeapAuditReport(const char *scene) {AW_HeapAuditPhase(scene,"snapshot");}

qboolean	hunk_tempactive;
int		hunk_tempmark;

void R_FreeTextures (void);

/*
==============
Hunk_Check

Run consistancy and sentinal trahing checks
==============
*/
void Hunk_Check (void)
{
	hunk_t	*h;

	for (h = (hunk_t *)hunk_base ; (byte *)h != hunk_base + hunk_low_used ; )
	{
		if (h->sentinal != HUNK_SENTINAL)
			Sys_Error ("Hunk_Check: trahsed sentinal");
		if (h->size < 16 || h->size + (byte *)h - hunk_base > hunk_size)
			Sys_Error ("Hunk_Check: bad size");
		h = (hunk_t *)((byte *)h+h->size);
	}
}

/*
==============
Hunk_Print

If "all" is specified, every single allocation is printed.
Otherwise, allocations with the same name will be totaled up before printing.
==============
*/
void Hunk_Print (qboolean all)
{
	hunk_t	*h, *next, *endlow, *starthigh, *endhigh;
	int		count, sum;
	int		totalblocks;
	char	name[9];

	name[8] = 0;
	count = 0;
	sum = 0;
	totalblocks = 0;

	h = (hunk_t *)hunk_base;
	endlow = (hunk_t *)(hunk_base + hunk_low_used);
	starthigh = (hunk_t *)(hunk_base + hunk_size - hunk_high_used);
	endhigh = (hunk_t *)(hunk_base + hunk_size);

	Con_Printf ("          :%8i total hunk size\n", hunk_size);
	Con_Printf ("-------------------------\n");

	while (1)
	{
	//
	// skip to the high hunk if done with low hunk
	//
		if ( h == endlow )
		{
			Con_Printf ("-------------------------\n");
			Con_Printf ("          :%8i REMAINING\n", hunk_size - hunk_low_used - hunk_high_used);
			Con_Printf ("-------------------------\n");
			h = starthigh;
		}

	//
	// if totally done, break
	//
		if ( h == endhigh )
			break;

	//
	// run consistancy checks
	//
		if (h->sentinal != HUNK_SENTINAL)
			Sys_Error ("Hunk_Check: trahsed sentinal");
		if (h->size < 16 || h->size + (byte *)h - hunk_base > hunk_size)
			Sys_Error ("Hunk_Check: bad size");

		next = (hunk_t *)((byte *)h+h->size);
		count++;
		totalblocks++;
		sum += h->size;

	//
	// print the single block
	//
		memcpy (name, h->name, 8);
		if (all)
			Con_Printf ("%8p :%8i %8s\n",h, h->size, name);

	//
	// print the total
	//
		if (next == endlow || next == endhigh ||
		strncmp (h->name, next->name, 8) )
		{
			if (!all)
				Con_Printf ("          :%8i %8s (TOTAL)\n",sum, name);
			count = 0;
			sum = 0;
		}

		h = next;
	}

	Con_Printf ("-------------------------\n");
	Con_Printf ("%8i total blocks\n", totalblocks);

}

/*
===================
Hunk_AllocName
===================
*/
void *Hunk_AllocName (int size, char *name)
{
	hunk_t	*h;

#ifdef PARANOID
	Hunk_Check ();
#endif

	if (size < 0)
		Sys_Error ("Hunk_Alloc: bad size: %i", size);

	size = sizeof(hunk_t) + ((size+15)&~15);

	if (hunk_size - hunk_low_used - hunk_high_used < size || aw_hunk_fail_test) {
        aw_hunk_fail_test=0;   /* the test aid fails one allocation, as a full Hunk would */
        AW_HeapAuditFailed("low-hunk",size,hunk_size-hunk_low_used-hunk_high_used);
        if(aw_alloc_failed)aw_alloc_failed("hunk",name,size,hunk_size-hunk_low_used-hunk_high_used);
		Sys_Error ("Hunk_Alloc %s: need %ld bytes, free %ld of %ld",name,
			(long)size,(long)(hunk_size-hunk_low_used-hunk_high_used),(long)hunk_size);
    }

	h = (hunk_t *)(hunk_base + hunk_low_used);
	hunk_low_used += size;
    AW_HeapAuditAllocated(size,name);

	Cache_FreeLow (hunk_low_used);

	memset (h, 0, size);

	h->size = size;
	h->sentinal = HUNK_SENTINAL;
	Q_strncpy (h->name, name, 8);

	return (void *)(h+1);
}

/*
===================
Hunk_Alloc
===================
*/
void *Hunk_Alloc (int size)
{
	return Hunk_AllocName (size, "unknown");
}

int	Hunk_LowMark (void)
{
	return hunk_low_used;
}

void Hunk_FreeToLowMark (int mark)
{
	if (mark < 0 || mark > hunk_low_used)
		Sys_Error ("Hunk_FreeToLowMark: bad mark %i", mark);
	memset (hunk_base + mark, 0, hunk_low_used - mark);
	hunk_low_used = mark;
}

int	Hunk_HighMark (void)
{
	if (hunk_tempactive)
	{
		hunk_tempactive = false;
		Hunk_FreeToHighMark (hunk_tempmark);
	}

	return hunk_high_used;
}

void Hunk_FreeToHighMark (int mark)
{
	if (hunk_tempactive)
	{
		hunk_tempactive = false;
		Hunk_FreeToHighMark (hunk_tempmark);
	}
	if (mark < 0 || mark > hunk_high_used)
		Sys_Error ("Hunk_FreeToHighMark: bad mark %i", mark);
	memset (hunk_base + hunk_size - hunk_high_used, 0, hunk_high_used - mark);
	hunk_high_used = mark;
}


/*
===================
Hunk_HighAllocName
===================
*/
void *Hunk_HighAllocName (int size, char *name)
{
	hunk_t	*h;

	if (size < 0)
		Sys_Error ("Hunk_HighAllocName: bad size: %i", size);

	if (hunk_tempactive)
	{
		Hunk_FreeToHighMark (hunk_tempmark);
		hunk_tempactive = false;
	}

#ifdef PARANOID
	Hunk_Check ();
#endif

	size = sizeof(hunk_t) + ((size+15)&~15);

	if (hunk_size - hunk_low_used - hunk_high_used < size)
	{
		AW_HeapAuditFailed("high-hunk",size,hunk_size-hunk_low_used-hunk_high_used);
		Con_Printf ("Hunk_HighAlloc: failed on %i bytes\n",size);
		return NULL;
	}

	hunk_high_used += size;
    AW_HeapAuditAllocated(size,name);
	Cache_FreeHigh (hunk_high_used);

	h = (hunk_t *)(hunk_base + hunk_size - hunk_high_used);

	memset (h, 0, size);
	h->size = size;
	h->sentinal = HUNK_SENTINAL;
	Q_strncpy (h->name, name, 8);

	return (void *)(h+1);
}


/*
=================
Hunk_TempAlloc

Return space from the top of the hunk
=================
*/
void *Hunk_TempAlloc (int size)
{
	void	*buf;

	size = (size+15)&~15;

	if (hunk_tempactive)
	{
		Hunk_FreeToHighMark (hunk_tempmark);
		hunk_tempactive = false;
	}

	hunk_tempmark = Hunk_HighMark ();

	buf = Hunk_HighAllocName (size, "temp");

	hunk_tempactive = true;

	return buf;
}

/*
===============================================================================

CACHE MEMORY

===============================================================================
*/

typedef struct cache_system_s
{
	int						size;		// including this header
	cache_user_t			*user;
	char					name[16];
	struct cache_system_s	*prev, *next;
	struct cache_system_s	*lru_prev, *lru_next;	// for LRU flushing
} cache_system_t;
/* AmiWind (ARRIVAL-LONG-FRAME-DEV6-59): a block in use that is in no LRU list is pinned (Cache_Pin): never evicted
 * for room. No field of its own: the header keeps its size, so cache layouts stay byte for byte. */
#define CACHE_PINNED(cs)	((cs)->lru_next == NULL)
unsigned long aw_cache_pinned_bytes;

cache_system_t *Cache_TryAlloc (int size, qboolean nobottom);
void Cache_UnlinkLRU (cache_system_t *cs);
void Cache_MakeLRU (cache_system_t *cs);

cache_system_t	cache_head;
/* AmiWind (FIGHT-FRAMES-REOPEN-MODELS-74, v0.0.76): the two frame marks in the LRU list (Cache_FrameBegin, Cache_Victim
 * below). In no block list and never freed; in the LRU list only at aw_cache_peek 1, after the first frame. */
static cache_system_t	cache_frame_mark[2];
static int				cache_frames_on;

/* AmiWind (FIGHT-FRAMES-REOPEN-MODELS-74): a pinned block lives at the top end of the cache, so it never splits the
 * room the LRU gives the area's models. Pinned where they happened to load, the player's kept parts (29 blocks of the
 * body's and the arms' sets, 959 KB) cut the cache into pieces smaller than one actor (one person about 240 KB): with
 * the drawn set fitting in all, a load found no contiguous room, the LRU evicted the models drawn earlier in the same
 * frame, and every frame read them all from disk again (Arrille's Tradehouse by its back door: 135-150 files a frame,
 * about 2 frames a second). A block that becomes pinned (Cache_Pin) moves up into the highest free span above it, and a
 * pinned block a hunk moves (Cache_Move) goes into the highest free span; the LRU's blocks still fill from the bottom,
 * as the original's do, so the pinned blocks gather at the top and the LRU's room stays in one piece. Nothing changes
 * in what a block holds or in what is drawn. */

/*
============
Cache_TryAllocHigh

AmiWind: like Cache_TryAlloc, from the top down: the highest free span between the hunk marks that holds SIZE, the
block put at the span's top end. The marks are the new ones while a hunk grows (Hunk_AllocName and Hunk_HighAllocName
move them before they clear the cache), so nothing is put where the hunk is growing. ABOVE: only a place higher than
it (NULL: anywhere); NOBOTTOM: not in the span below the lowest block, as Cache_TryAlloc's.
============
*/
static cache_system_t *Cache_TryAllocHigh (int size, byte *above, qboolean nobottom)
{
	cache_system_t	*cs, *next = NULL, *new;
	byte			*start, *end, *low, *top, *at = NULL;

	low = hunk_base + hunk_low_used;
	top = hunk_base + hunk_size - hunk_high_used;
	start = low;
	cs = cache_head.next;
	while (1)
	{
		end = cs == &cache_head || (byte *)cs > top ? top : (byte *)cs;
		if (start < low)
			start = low;	/* a block the low side is growing over: no room beside it */
		/* the spans come in address order: the last that holds it is the highest */
		if ((!nobottom || cs != cache_head.next) && end - start >= size && (!above || end - size > above))
		{
			at = end - size;
			next = cs;
		}
		if (cs == &cache_head || (byte *)cs >= top)
			break;
		start = (byte *)cs + cs->size;
		cs = cs->next;
	}
	if (!at)
		return NULL;
	new = (cache_system_t *)at;
	memset (new, 0, sizeof(*new));
	new->size = size;
	new->next = next;
	new->prev = next->prev;
	next->prev->next = new;
	next->prev = new;
	Cache_MakeLRU (new);
	return new;
}

/* AmiWind: a block just pinned moves up into the highest free span above it, when there is one (its old place is the
 * LRU's again); the user's pointer follows it, as a hunk move's does */
static void Cache_PinLift (cache_system_t *c)
{
	cache_system_t	*new;

	new = Cache_TryAllocHigh (c->size, (byte *)c, false);
	if (!new)
		return;
	Q_memcpy (new+1, c+1, c->size - sizeof(cache_system_t));
	new->user = c->user;
	Q_memcpy (new->name, c->name, sizeof(new->name));
	Cache_UnlinkLRU (new);
	aw_cache_pinned_bytes += new->size;
	aw_cache_moves++;aw_cache_preserve_free=1;
	Cache_Free (c->user);
	aw_cache_preserve_free=0;
	new->user->data = (void *)(new+1);
}

/*
===========
Cache_Move
===========
*/
void Cache_Move ( cache_system_t *c)
{
	cache_system_t		*new;

// we are clearing up space at the bottom, so only allocate it late
	/* AmiWind (FIGHT-FRAMES-REOPEN-MODELS-74): a pinned block to the top end, never into the LRU's room */
	new = CACHE_PINNED (c) ? Cache_TryAllocHigh (c->size, NULL, true) : Cache_TryAlloc (c->size, true);
	if (new)
	{
//		Con_Printf ("cache_move ok\n");

		Q_memcpy ( new+1, c+1, c->size - sizeof(cache_system_t) );
		new->user = c->user;
		if (CACHE_PINNED (c))
		{	// a pinned block stays pinned where it moves (out of the LRU)
			Cache_UnlinkLRU (new);
			aw_cache_pinned_bytes += new->size;
		}
		Q_memcpy (new->name, c->name, sizeof(new->name));
		aw_cache_moves++;aw_cache_preserve_free=1;
		Cache_Free (c->user);
        aw_cache_preserve_free=0;
		new->user->data = (void *)(new+1);
	}
	else
	{
//		Con_Printf ("cache_move failed\n");

		aw_cache_evictions++;aw_cache_evicted++;
		Cache_Free (c->user);		// tough luck...
	}
}

/*
============
Cache_FreeLow

Throw things out until the hunk can be expanded to the given point
============
*/
void Cache_FreeLow (int new_low_hunk)
{
	cache_system_t	*c;

	while (1)
	{
		c = cache_head.next;
		if (c == &cache_head)
			return;		// nothing in cache at all
		if ((byte *)c >= hunk_base + new_low_hunk)
			return;		// there is space to grow the hunk
		Cache_Move ( c );	// reclaim the space
	}
}

/*
============
Cache_FreeHigh

Throw things out until the hunk can be expanded to the given point
============
*/
void Cache_FreeHigh (int new_high_hunk)
{
	cache_system_t	*c, *prev;

	prev = NULL;
	while (1)
	{
		c = cache_head.prev;
		if (c == &cache_head)
			return;		// nothing in cache at all
		if ( (byte *)c + c->size <= hunk_base + hunk_size - new_high_hunk)
			return;		// there is space to grow the hunk
		if (c == prev) {
			aw_cache_evictions++;aw_cache_evicted++;
			Cache_Free (c->user);	// didn't move out of the way
        }
		else
		{
			Cache_Move (c);	// try to move it
			prev = c;
		}
	}
}

void Cache_UnlinkLRU (cache_system_t *cs)
{
	if (!cs->lru_next || !cs->lru_prev)
		Sys_Error ("Cache_UnlinkLRU: NULL link");

	cs->lru_next->lru_prev = cs->lru_prev;
	cs->lru_prev->lru_next = cs->lru_next;

	cs->lru_prev = cs->lru_next = NULL;
}

void Cache_MakeLRU (cache_system_t *cs)
{
	if (cs->lru_next || cs->lru_prev)
		Sys_Error ("Cache_MakeLRU: active link");

	cache_head.lru_next->lru_prev = cs;
	cs->lru_next = cache_head.lru_next;
	cs->lru_prev = &cache_head;
	cache_head.lru_next = cs;
}

/*
============
Cache_TryAlloc

Looks for a free block of memory between the high and low hunk marks
Size should already include the header and padding
============
*/
cache_system_t *Cache_TryAlloc (int size, qboolean nobottom)
{
	cache_system_t	*cs, *new;

// is the cache completely empty?

	if (!nobottom && cache_head.prev == &cache_head)
	{
		if (hunk_size - hunk_high_used - hunk_low_used < size) {
            AW_HeapAuditFailed("cache",size,hunk_size-hunk_low_used-hunk_high_used);
            if(aw_alloc_failed)aw_alloc_failed("cache","cache",size,hunk_size-hunk_low_used-hunk_high_used);
			Sys_Error ("Cache_TryAlloc: %i is greater then free hunk", size);
        }

		new = (cache_system_t *) (hunk_base + hunk_low_used);
		memset (new, 0, sizeof(*new));
		new->size = size;

		cache_head.prev = cache_head.next = new;
		new->prev = new->next = &cache_head;

		Cache_MakeLRU (new);
		return new;
	}

// search from the bottom up for space

	new = (cache_system_t *) (hunk_base + hunk_low_used);
	cs = cache_head.next;

	do
	{
		if (!nobottom || cs != cache_head.next)
		{
			if ( (byte *)cs - (byte *)new >= size)
			{	// found space
				memset (new, 0, sizeof(*new));
				new->size = size;

				new->next = cs;
				new->prev = cs->prev;
				cs->prev->next = new;
				cs->prev = new;

				Cache_MakeLRU (new);

				return new;
			}
		}

	// continue looking
		new = (cache_system_t *)((byte *)cs + cs->size);
		cs = cs->next;

	} while (cs != &cache_head);

// try to allocate one at the very end
	if ( hunk_base + hunk_size - hunk_high_used - (byte *)new >= size)
	{
		memset (new, 0, sizeof(*new));
		new->size = size;

		new->next = &cache_head;
		new->prev = cache_head.prev;
		cache_head.prev->next = new;
		cache_head.prev = new;

		Cache_MakeLRU (new);

		return new;
	}

	return NULL;		// couldn't allocate
}

/*
============
Cache_LargestFree

AmiWind: the largest block Cache_TryAlloc would find now (the same bottom-up
search), so an optional load can be refused instead of evicting anything.
Read-only: no LRU change.
============
*/
int Cache_LargestFree (void)
{
	cache_system_t	*cs;
	byte			*start;
	int				gap, best = 0;

	start = hunk_base + hunk_low_used;
	for (cs = cache_head.next ; cs != &cache_head ; cs = cs->next)
	{
		gap = (byte *)cs - start;
		if (gap > best)
			best = gap;
		start = (byte *)cs + cs->size;
	}
	gap = (hunk_base + hunk_size - hunk_high_used) - start;
	if (gap > best)
		best = gap;
	return best;
}

/*
============
Cache_Flush

Throw everything out, so new data will be demand cached
============
*/
void Cache_Flush (void)
{
	while (cache_head.next != &cache_head)
		Cache_Free ( cache_head.next->user );	// reclaim the space
}


/*
============
Cache_Print

============
*/
void Cache_Print (void)
{
	cache_system_t	*cd;

	for (cd = cache_head.next ; cd != &cache_head ; cd = cd->next)
	{
		Con_Printf ("%8i : %s\n", cd->size, cd->name);
	}
}

/*
============
Cache_Report

============
*/
void Cache_Report (void)
{
	Con_DPrintf ("%4.1f megabyte data cache\n", (hunk_size - hunk_high_used - hunk_low_used) / (float)(1024*1024) );
}

/*
============
Cache_Compact

============
*/
void Cache_Compact (void)
{
}

/*
============
Cache_Init

============
*/
/* "chim zone": the small zone (Z_Malloc) in one line, for the long-trip leak
 * check: its size, free bytes in how many runs, the
 * largest run, and the used blocks with their bytes (headers included). A
 * leak grows the used blocks lap after lap; the largest run alone also moves
 * as Z_Malloc's rover walks the zone. "chim zone blocks" lists every block
 * (chim_world.c Status; no registered command of its own). */
void AW_ZoneLine (int blocks)
{
	memblock_t *block;
	int free_bytes = 0, free_runs = 0, largest = 0, used = 0, used_bytes = 0;
	if (!mainzone)
		return;
	for (block = mainzone->blocklist.next ; block != &mainzone->blocklist ; block = block->next)
	{
		if (blocks)
			Con_Printf ("  %s %ld\n", block->tag ? "used" : "free", (long)block->size);
		if (block->tag)
		{
			used++;
			used_bytes += block->size;
		}
		else
		{
			free_runs++;
			free_bytes += block->size;
			if (block->size > largest)
				largest = block->size;
		}
	}
	Con_Printf ("zone: %ld bytes; free %ld in %ld runs, largest %ld; used %ld blocks, %ld bytes\n",
		(long)(free_bytes + used_bytes), (long)free_bytes, (long)free_runs, (long)largest, (long)used, (long)used_bytes);
}

void Cache_Init (void)
{
	cache_head.next = cache_head.prev = &cache_head;
	cache_head.lru_next = cache_head.lru_prev = &cache_head;
	cache_frame_mark[0].lru_next = cache_frame_mark[0].lru_prev = NULL;	/* no frame marks until the first frame */
	cache_frame_mark[1].lru_next = cache_frame_mark[1].lru_prev = NULL;
	cache_frames_on = 0;

	Cmd_AddCommand ("flush", Cache_Flush);
}

/*
==============
Cache_Free

Frees the memory and removes it from the LRU list
==============
*/
void Cache_Free (cache_user_t *c)
{
	cache_system_t	*cs;

	if (!c->data)
		Sys_Error ("Cache_Free: not allocated");

	cs = ((cache_system_t *)c->data) - 1;
    if(!aw_cache_preserve_free)aw_cache_bytes-=cs->size;

	cs->prev->next = cs->next;
	cs->next->prev = cs->prev;
	cs->next = cs->prev = NULL;

	c->data = NULL;

	if (CACHE_PINNED (cs))
	{	// never in the LRU list
		aw_cache_pinned_bytes -= cs->size;
		return;
	}
	Cache_UnlinkLRU (cs);
}

/*
==============
Cache_Pin

AmiWind (ARRIVAL-LONG-FRAME-DEV6-59): ON 1 takes the block out of the LRU list, so a lack of room never evicts it
(the player's assembled body parts: built once, kept); ON 0 puts it back. A hunk move still moves it (pinned), a
flush still frees it. The pinned bytes in all: aw_cache_pinned_bytes. Since FIGHT-FRAMES-REOPEN-MODELS-74 a block that
becomes pinned moves up to the top end when there is room above it (Cache_PinLift): C->data then points at its new
place, so a caller asks for the data after pinning, never keeps the pointer from before.
==============
*/
void Cache_Pin (cache_user_t *c, int on)
{
	cache_system_t	*cs;
	if (!c || !c->data)
		return;
	cs = ((cache_system_t *)c->data) - 1;
	if (on && !CACHE_PINNED (cs))
	{
		Cache_UnlinkLRU (cs);
		aw_cache_pinned_bytes += cs->size;
		Cache_PinLift (cs);	/* to the top end: the LRU's room stays in one piece (FIGHT-FRAMES-REOPEN-MODELS-74) */
	}
	else if (!on && CACHE_PINNED (cs))
	{
		aw_cache_pinned_bytes -= cs->size;
		Cache_MakeLRU (cs);
	}
}

/*
==============
Cache_Pinned

AmiWind (AREA-CHANGE-MEMORY-64): 1 when C holds a block that is pinned (Cache_Pin), 0 when it holds none or one in the
LRU. model.c Mod_ClearAll asks it at every area change: the previous area's unpinned models are freed there, the kept
ones stay (declared in model.c, not in zone.h: a header a world stage keys).
==============
*/
int Cache_Pinned (cache_user_t *c)
{
	if (!c || !c->data)
		return 0;
	return CACHE_PINNED (((cache_system_t *)c->data) - 1);
}



/*
==============
Cache_Check
==============
*/
void *Cache_Check (cache_user_t *c)
{
	cache_system_t	*cs;

	if (!c->data)
		return NULL;

	cs = ((cache_system_t *)c->data) - 1;

// move to head of LRU (a pinned block is in none)
	if (!CACHE_PINNED (cs))
	{
		Cache_UnlinkLRU (cs);
		Cache_MakeLRU (cs);
	}

	return c->data;
}

/*
==============
Cache_Resident

AmiWind (MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75): C's data when its block is in the cache, NULL when it is not,
for a pass that looks at every actor of the map, seen or not (aw_animkit.c AW_AnimPickPreSend, aw_npc_lod.c
AW_NpcLodFrame). Cache_Check also makes the block the most recently used: called for every actor every frame it kept
the models of actors nobody sees at the head of the LRU, so a model the view needed was thrown out first, and a turn
of the camera read the models it had just drawn from disk again. aw_cache_peek 1 (the default; saved; dbg cache peek;
Options > Video > Model cache): nothing moves, the block ages by what is drawn (the renderer's own Cache_Check and
Mod_Extradata); 0: Cache_Check itself, as before. Nothing is ever loaded here: NULL means not in memory. The caller
reads the data at once, with no call between that could free it.
==============
*/
cvar_t aw_cache_peek = {"aw_cache_peek", "1", true};	/* registered in aw_animkit.c AW_AnimPickInit */
void *Cache_Resident (cache_user_t *c)
{
	if (aw_cache_peek.value <= 0)
		return Cache_Check (c);
	return c->data;
}

/*
==============
Cache_FrameBegin

AmiWind (FIGHT-FRAMES-REOPEN-MODELS-74, v0.0.76): the start of a frame (host.c _Host_Frame, every frame that runs;
declared there, not in zone.h: a header a world stage keys). At aw_cache_peek 1 two marks in the LRU list keep the
frames apart without a field in any block (the block header keeps its size): above the first mark the blocks this frame
used, between the marks those the previous frame used and this one has not yet, below the second every older block.
Every use still moves its block to the head (Cache_Check, Cache_Alloc), above the first mark. At 0 (Classic) the marks
are out of the list, so the list is Quake's own. Cost: the two marks and their switch are 84 bytes of the engine's
data on the 68040 (two 40-byte block headers and an int; nothing in the cache or the hunk); six link moves a frame.
==============
*/
void Cache_FrameBegin (void);
void Cache_FrameBegin (void)
{
	cache_system_t	*now = &cache_frame_mark[0], *before = &cache_frame_mark[1];

	if (aw_cache_peek.value <= 0)
	{
		if (cache_frames_on)
		{	/* Classic: the marks leave the list */
			Cache_UnlinkLRU (now);
			Cache_UnlinkLRU (before);
			cache_frames_on = 0;
		}
		return;
	}
	if (!cache_frames_on)
	{	/* every block in the cache is older than the two frames */
		Cache_MakeLRU (before);
		Cache_MakeLRU (now);
		cache_frames_on = 1;
		return;
	}
	/* the previous frame's blocks are older now: the second mark goes to just below the first */
	Cache_UnlinkLRU (before);
	before->lru_prev = now;
	before->lru_next = now->lru_next;
	now->lru_next->lru_prev = before;
	now->lru_next = before;
	/* and this frame's are the previous one's: the first mark goes to the head */
	Cache_UnlinkLRU (now);
	Cache_MakeLRU (now);
}

#define CACHE_MARK(cs)	((cs) == &cache_frame_mark[0] || (cs) == &cache_frame_mark[1])

/*
==============
Cache_Victim

AmiWind (FIGHT-FRAMES-REOPEN-MODELS-74, v0.0.76): the block Cache_Alloc frees next to make room, NULL when no block is
left to free. Classic (aw_cache_peek 0, and before the first frame): the least recently used, Quake's choice. A frame
that asks for more models than the cache holds then reads every one of them again in every frame: each load throws out
the block used longest ago, which is the one the next frame asks for first (at 32 MB the Black Shalk Cornerclub after a
fight, the people's and the items' models, about a hundred file lookups a frame). Drawn first (1, the default), in this
order:
 1. a block neither of the last two frames used, the oldest first: the least recently used, as long as one is left;
 2. the previous frame's newest block that this frame has not used: the one this frame asks for last, if at all;
 3. this frame's oldest block: the least recently used again.
Only what does not fit is read again, not every model. 2 takes no block this frame has used: whatever a caller holds
from this frame's Cache_Check is never its choice (a caller of Cache_Resident reads at once, as before). 1 and 3 are the
LRU's own choice. Cost: a few pointer compares for each block freed; nothing when nothing is freed.
==============
*/
static cache_system_t *Cache_Victim (void)
{
	cache_system_t	*cs = cache_head.lru_prev;

	if (!cache_frames_on || aw_cache_peek.value <= 0)
	{	/* the least recently used block (marks left in the list by a switch to 0 this frame are passed over) */
		while (cs != &cache_head && CACHE_MARK (cs))
			cs = cs->lru_prev;
		return cs == &cache_head ? NULL : cs;
	}
	if (!CACHE_MARK (cs))
		return cs;							/* 1: below the second mark */
	cs = cache_frame_mark[0].lru_next;		/* 2: just below the first mark */
	if (cs != &cache_frame_mark[1])
		return cs;
	cs = cache_frame_mark[0].lru_prev;		/* 3: just above it */
	return cs == &cache_head ? NULL : cs;
}


/*
==============
Cache_Alloc
==============
*/
void *Cache_Alloc (cache_user_t *c, int size, char *name)
{
	cache_system_t	*cs, *victim;

	if (c->data)
		Sys_Error ("Cache_Alloc: allready allocated");

	if (size <= 0)
		Sys_Error ("Cache_Alloc: size %i", size);

	size = (size + sizeof(cache_system_t) + 15) & ~15;
    if(size>aw_cache_largest_request)aw_cache_largest_request=size;

// find memory for it
	while (1)
	{
		cs = Cache_TryAlloc (size, false);
		if (cs)
		{
			strncpy (cs->name, name, sizeof(cs->name)-1);
			c->data = (void *)(cs+1);
			cs->user = c;
            aw_cache_bytes+=size;if(aw_cache_bytes>aw_cache_peak)aw_cache_peak=aw_cache_bytes;
			break;
		}

	// free the least recently used cahedat
		/* AmiWind: the block Cache_Victim names (FIGHT-FRAMES-REOPEN-MODELS-74; the least recently used at 0) */
		if (!(victim = Cache_Victim ()))
		{
			if(aw_alloc_failed)aw_alloc_failed("cache",name,size,Cache_LargestFree());
			Sys_Error ("Cache_Alloc: out of memory");
		}
													// not enough memory at all
		aw_cache_evictions++;aw_cache_evicted++;
		Cache_Free ( victim->user );
	}

	return Cache_Check (c);
}

//============================================================================


/*
========================
Memory_Init
========================
*/
void Memory_Init (void *buf, int size)
{
	int p;
	int zonesize = DYNAMIC_SIZE;

	hunk_base = buf;
	hunk_size = size;
	hunk_low_used = 0;
	hunk_high_used = 0;

	Cache_Init ();
	p = COM_CheckParm ("-zone");
	if (p)
	{
		if (p < com_argc-1)
			zonesize = Q_atoi (com_argv[p+1]) * 1024;
		else
			Sys_Error ("Memory_Init: you must specify a size in KB after -zone");
	}
	mainzone = Hunk_AllocName (zonesize, "zone" );
	Z_ClearZone (mainzone, zonesize);
}
