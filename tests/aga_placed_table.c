/* SPDX-License-Identifier: GPL-2.0-or-later
 * The engine's table trace as a shared library for the Python tests (tests/test_chim_placed_trace.py,
 * tests/test_local_route_world.py): placements added one at a time, each its piece table loaded as chim_models.c loads
 * it (ChimPlaced_TableLoad) and its matrix made as chim_room.c makes it (ChimPlaced_AnglesMatrix), then a trace against
 * one placement as chim_chunks.c ChimChunks_ClipPlace makes it (ChimPlaced_TraceTable). Built with mathlib.c,
 * chim/chim_placed_clip.c and chim/chim_format.c of the tree.
 */
#include "quakedef.h"
#include "chim/chim_placed_clip.h"
#include <stdarg.h>

server_t sv;
void Sys_Error (char *fmt, ...)
{
	va_list ap;
	va_start (ap, fmt);
	vfprintf (stderr, fmt, ap);
	va_end (ap);
	exit (1);
}
void Con_DPrintf (char *fmt, ...)
{
	(void)fmt;
}

#define PT_MAX 4096
typedef struct
{
	unsigned char	*table;
	float			m[3][3];
	float			origin[3];
} pt_place_t;
static pt_place_t places[PT_MAX];
static int count;

/* one placement: TABLE (a model's lump 4 as stored, BYTES long; copied), ANGLES (pitch yaw roll, degrees), ORIGIN.
 * Returns its index, -1 when the engine refuses the table (the model keeps its stored hull). */
int pt_add (const unsigned char *table, long bytes, const float angles[3], const float origin[3])
{
	pt_place_t *p;
	if (count >= PT_MAX)
		return -1;
	p = &places[count];
	p->table = malloc (bytes > 0 ? bytes : 1);
	memcpy (p->table, table, bytes);
	if (!ChimPlaced_TableLoad (p->table, bytes))
	{
		free (p->table);
		return -1;
	}
	ChimPlaced_AnglesMatrix (angles, p->m);
	VectorCopy (origin, p->origin);
	return count++;
}

/* the box MINS..MAXS swept START -> END against placement K: 1 with OUT = fraction, normal xyz, startsolid,
 * allsolid; 0 when the trace meets more than the scratch holds (the engine then traces the stored hull) */
int pt_trace (int k, const float start[3], const float end[3], const float mins[3], const float maxs[3], float *out)
{
	trace_t t;
	memset (&t, 0, sizeof(t));
	t.fraction = 1;
	VectorCopy (end, t.endpos);
	if (k < 0 || k >= count || !ChimPlaced_TraceTable (places[k].table, (const float (*)[3])places[k].m,
		places[k].origin, start, mins, maxs, end, &t))
		return 0;
	out[0] = t.fraction;
	out[1] = t.plane.normal[0];
	out[2] = t.plane.normal[1];
	out[3] = t.plane.normal[2];
	out[4] = t.startsolid ? 1 : 0;
	out[5] = t.allsolid ? 1 : 0;
	return 1;
}

/* the matrix placement K was given (model -> world, rows the world axes) */
void pt_matrix (int k, float *out)
{
	int i, j;
	for (i=0 ; i<3 ; i++)
		for (j=0 ; j<3 ; j++)
			out[3*i+j] = places[k].m[i][j];
}

void pt_clear (void)
{
	while (count > 0)
		free (places[--count].table);
}
