/* SPDX-License-Identifier: GPL-2.0-or-later
 * Sotha Sil's hot oil pools' own drift in the engine (aw_oil.h; OIL-POOL-SURFACE-LOOK-72, OIL-POOL-SURFACE-STATIC-72,
 * v0.0.72).
 *
 * aw_oil (not saved; dbg oil 0|1; the image's default-game.cfg states it): 1, the default, draws every oil pool texture
 * straight from one block composed of the original's drifting layers; 0 draws the pools as before, Quake's warp of the
 * baked texture (d_scan.c Turbulent8, aw_ghostfence). A turbulent texture is an oil texture when the 64 x 64 block it
 * is drawn from hashes to one of id1/world/oil.awo's checksums. The answer is remembered by the texture's address and
 * name and sixteen of its texels (OIL_SEEN), so another texture loaded at the same address with the same name (the
 * next room's "*lava") is looked at again. The textures themselves are never written: d_edge.c draws from this file's
 * block instead, so aw_oil 0 shows the baked texture at once.
 *
 * Cost: resident the table (at most AW_OIL_BYTES, 9,300 bytes), the drawn block (4 KB of BSS) and the remembered
 * textures; with an oil pool in view and aw_oil 1, one compose each time a layer moves by a texel (the loop's step,
 * a few times a second: 64 row copies and 4,096 texels laid over); per pool pixel the same span loop as before
 * (Turbulent8 on the still table). Nothing with aw_oil 0 but one test a turbulent surface. */
#include "quakedef.h"
#include "r_local.h"
#include "aw_oil.h"
#include "aw_curtain.h"	/* AW_CurtainHash: the builder's fnv1a */

#define OIL_PATH	"world/oil.awo"
#define OIL_SEEN	64
#define OIL_PROBES	16

static cvar_t aw_oil = {"aw_oil", "1"};
static unsigned char table_bytes[AW_OIL_BYTES];
static aw_oil_t table;
static int table_state;			/* 0 not read yet, 1 ready, -1 none in this image */
static unsigned char block[AW_OIL_SIZE * AW_OIL_SIZE];
static int block_step = -1;
typedef struct {const texture_t *tx; char name[16]; unsigned char probe[OIL_PROBES]; int oil;} seen_t;
static seen_t seen[OIL_SEEN];
static int seen_next;
extern unsigned char *(*aw_oil_block) (texture_t *tx);	/* d_edge.c */

static void table_read (void)
{
	FILE *f = NULL;
	int size;
	table_state = -1;
	size = COM_FOpenFile (OIL_PATH, &f);
	if (!f)
		return;
	if (size > 0 && size <= AW_OIL_BYTES && fread (table_bytes, 1, (size_t)size, f) == (size_t)size &&
		AW_OilParse (table_bytes, (unsigned long)size, &table))
		table_state = 1;
	fclose (f);
	if (table_state < 0)
		Con_Printf ("%s: not an oil table; the hot oil ripples as before.\n", OIL_PATH);
}

/* sixteen texels of the block, one every 257 (down the rows and across them) */
static void probe_of (const unsigned char *pixels, unsigned char *probe)
{
	int k;
	for (k = 0; k < OIL_PROBES; k++)
		probe[k] = pixels[k * 257];
}

/* 1 when TX is an oil pool texture of the table */
static int is_oil (const texture_t *tx)
{
	int i;
	unsigned char probe[OIL_PROBES];
	const unsigned char *pixels;
	seen_t *s;
	if (tx->width != AW_OIL_SIZE || tx->height != AW_OIL_SIZE || tx->offsets[0] <= 0)
		return 0;
	pixels = (const unsigned char *)tx + tx->offsets[0];
	probe_of (pixels, probe);
	for (i = 0; i < OIL_SEEN; i++)
		if (seen[i].tx == tx && !strncmp (seen[i].name, tx->name, sizeof(seen[i].name)) &&
			!memcmp (seen[i].probe, probe, sizeof(probe)))
			return seen[i].oil;
	s = &seen[seen_next];
	seen_next = (seen_next + 1) % OIL_SEEN;
	s->tx = tx;
	memcpy (s->name, tx->name, sizeof(s->name));
	memcpy (s->probe, probe, sizeof(probe));
	s->oil = AW_OilFind (&table, AW_CurtainHash (pixels, AW_OIL_SIZE * AW_OIL_SIZE));
	if (s->oil)
		Con_DPrintf ("aw_oil: %s drawn from the original's layers\n", tx->name);
	return s->oil;
}

/* d_edge.c: the block a turbulent surface of TX is drawn from, straight, or NULL to draw it as before */
static unsigned char *oil_block (texture_t *tx)
{
	int step;
	if (!aw_oil.value || !tx || tx->name[0] != '*')
		return NULL;
	if (!table_state)
		table_read ();
	if (table_state < 0 || !is_oil (tx))
		return NULL;
	step = AW_OilStep (&table, (unsigned long)(cl.time * 1000.0));
	if (step != block_step)
	{
		AW_OilCompose (&table, step, block);
		block_step = step;
	}
	return block;
}

void AW_OilInit (void)
{
	Cvar_RegisterVariable (&aw_oil);
	aw_oil_block = oil_block;
}
