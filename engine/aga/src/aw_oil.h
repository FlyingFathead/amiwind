/* SPDX-License-Identifier: GPL-2.0-or-later
 * Sotha Sil's hot oil pools' own drift (OIL-POOL-SURFACE-LOOK-72, OIL-POOL-SURFACE-STATIC-72, v0.0.72).
 *
 * The original pool (meshes/i/act_hot_oil_512.nif) is a stack of textured layers, each slid by its own NiUVController:
 * the glowing hot oil (Tx_hot_oil, self-lit) drifting diagonally, and over it the dark crust plates (Tx_oil_crust,
 * blended by their alpha, lit by the room) drifting slowly along one axis. The room batch bakes the stack into one
 * 64 x 64 "*lava" texture that Quake's warp ripples. The builder writes id1/world/oil.awo (tools/oil_surface.py): the
 * visible layers as 64 x 64 palette textures turned onto the room face's texture axes (AW_OIL_CLEAR where an upper
 * layer shows the one under it), each layer's whole-texel offsets over the loop, and the checksums of the oil rooms'
 * "*lava" textures as the image's room maps hold them. With aw_oil 1 the engine composes the layers into one block
 * when an offset changes (AW_OilCompose: the bottom layer copied, the upper laid over it where not clear) and draws the
 * pools straight from it (d_edge.c), instead of Quake's warp of the baked texture (aw_oil 0).
 *
 * aw_oil_rules.c holds the pure part (no engine state: the host test compiles it alone); aw_oil.c the engine glue (the
 * setting, the file, the drawn block for d_edge.c). */
#ifndef AW_OIL_H
#define AW_OIL_H

#define AW_OIL_MAGIC	"AWO1"
#define AW_OIL_HEAD	20	/* tools/oil_surface.py HEAD */
#define AW_OIL_SIZE	64	/* the composed texture's side: the turbulent drawing's (d_scan.c Turbulent8) */
#define AW_OIL_LAYERS	2
#define AW_OIL_TEXTURES	16
#define AW_OIL_STEPS	256
#define AW_OIL_CLEAR	255	/* an upper layer's texel that shows the layer under it */
#define AW_OIL_BYTES	(AW_OIL_HEAD + 4 * AW_OIL_TEXTURES + AW_OIL_LAYERS * (AW_OIL_SIZE * AW_OIL_SIZE + 2 * AW_OIL_STEPS))

typedef struct {
	int layers, textures, steps;
	unsigned long period_ms;
	unsigned long hash[AW_OIL_TEXTURES];
	const unsigned char *texels[AW_OIL_LAYERS];	/* SIZE x SIZE palette indices, bottom layer first */
	const unsigned char *motion[AW_OIL_LAYERS];	/* steps x (U, V): the layer's offset in texels, 0..SIZE-1 */
} aw_oil_t;

/* The table in RAW (BYTES long; kept by the caller) into OUT: 1 when it is whole and within the bounds above. */
int AW_OilParse (const unsigned char *raw, unsigned long bytes, aw_oil_t *out);
/* The table's step at T_MS (0..steps-1): the loop's share of the time, in whole steps. */
int AW_OilStep (const aw_oil_t *o, unsigned long t_ms);
/* 1 when the table names the texture with checksum H (AW_CurtainHash of its 64 x 64 block), 0 when not. */
int AW_OilFind (const aw_oil_t *o, unsigned long h);
/* The composed texture of STEP (SIZE x SIZE palette indices into OUT): tools/oil_surface.py compose, the same steps. */
void AW_OilCompose (const aw_oil_t *o, int step, unsigned char *out);

/* aw_oil.c: the setting and the hook (d_edge.c aw_oil_block); called by AW_AtmosInit. */
void AW_OilInit (void);

#endif
