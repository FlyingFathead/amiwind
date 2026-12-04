/* SPDX-License-Identifier: GPL-2.0-or-later
 * The hot oil pools' table and compose (aw_oil.h): pure, no engine state (tests/test_oil_surface.py builds it alone
 * and checks it against the builder's Python twin, tools/oil_surface.py compose). */
#include <string.h>
#include "aw_oil.h"

static unsigned le16 (const unsigned char *p) {return (unsigned)p[0] | ((unsigned)p[1] << 8);}
static unsigned long le32 (const unsigned char *p)
{
	return (unsigned long)p[0] | ((unsigned long)p[1] << 8) | ((unsigned long)p[2] << 16) | ((unsigned long)p[3] << 24);
}

int AW_OilParse (const unsigned char *raw, unsigned long bytes, aw_oil_t *out)
{
	unsigned long at, need;
	int i, k;
	memset (out, 0, sizeof(*out));
	if (!raw || bytes < AW_OIL_HEAD || memcmp (raw, AW_OIL_MAGIC, 4) || le16 (raw + 4) != 1 ||
		le16 (raw + 6) != AW_OIL_SIZE || le16 (raw + 14) != 0)
		return 0;
	out->layers = (int)le16 (raw + 8);
	out->textures = (int)le16 (raw + 10);
	out->steps = (int)le16 (raw + 12);
	out->period_ms = le32 (raw + 16);
	if (out->layers < 1 || out->layers > AW_OIL_LAYERS || out->textures > AW_OIL_TEXTURES || out->steps < 1 ||
		out->steps > AW_OIL_STEPS || !out->period_ms || out->period_ms > 3600000UL)
		return 0;
	need = AW_OIL_HEAD + 4UL * out->textures + (unsigned long)out->layers * (AW_OIL_SIZE * AW_OIL_SIZE + 2UL * out->steps);
	if (need != bytes)
		return 0;
	at = AW_OIL_HEAD;
	for (i = 0; i < out->textures; i++, at += 4)
		out->hash[i] = le32 (raw + at);
	for (i = 0; i < out->layers; i++)
	{
		out->texels[i] = raw + at;
		at += AW_OIL_SIZE * AW_OIL_SIZE;
		out->motion[i] = raw + at;
		at += 2UL * out->steps;
		for (k = 0; k < 2 * out->steps; k++)
			if (out->motion[i][k] >= AW_OIL_SIZE)
				return 0;
	}
	/* the bottom layer covers the whole texture: no clear texel in it */
	for (k = 0; k < AW_OIL_SIZE * AW_OIL_SIZE; k++)
		if (out->texels[0][k] == AW_OIL_CLEAR)
			return 0;
	return 1;
}

int AW_OilStep (const aw_oil_t *o, unsigned long t_ms)
{
	/* (t mod period) < 3,600,000 and steps <= 256: the product stays under 2^32 */
	return (int)((t_ms % o->period_ms) * (unsigned long)o->steps / o->period_ms);
}

int AW_OilFind (const aw_oil_t *o, unsigned long h)
{
	int i;
	for (i = 0; o && i < o->textures; i++)
		if (o->hash[i] == h)
			return 1;
	return 0;
}

void AW_OilCompose (const aw_oil_t *o, int step, unsigned char *out)
{
	int x, y, l;
	for (l = 0; l < o->layers; l++)
	{
		int du = o->motion[l][2 * step], dv = o->motion[l][2 * step + 1];
		for (y = 0; y < AW_OIL_SIZE; y++)
		{
			const unsigned char *row = o->texels[l] + ((y + dv) & (AW_OIL_SIZE - 1)) * AW_OIL_SIZE;
			unsigned char *dst = out + y * AW_OIL_SIZE;
			if (!l)
			{
				/* the bottom layer: the row from its offset to the end, then its start */
				memcpy (dst, row + du, (size_t)(AW_OIL_SIZE - du));
				memcpy (dst + AW_OIL_SIZE - du, row, (size_t)du);
				continue;
			}
			for (x = 0; x < AW_OIL_SIZE; x++)
			{
				unsigned char p = row[(x + du) & (AW_OIL_SIZE - 1)];
				if (p != AW_OIL_CLEAR)
					dst[x] = p;
			}
		}
	}
}
