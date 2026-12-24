/* SPDX-License-Identifier: GPL-2.0-or-later
 * CONSOLE-LONG-FRAME-FLOOD-76: a run of slow frames prints its first frame whole, then one summary line every
 * AW_LONGRUN_EVERY_MS and one closing line, instead of two or three "Long frame" lines for every frame
 * (aw_longframe.h has the whole rule). No engine dependencies; host-tested (tests/aga_longframe_test.c).
 */
#include <stdio.h>
#include <string.h>
#include "aw_longframe.h"

static void Add (aw_longsum_t *s, double dt, const double *slot_time, int slots)
{
	int i;
	s->frames++;
	s->time += dt;
	if (dt > s->worst)
		s->worst = dt;
	for (i=0 ; i<slots ; i++)
		if (slot_time[i] > 0)
			s->slot[i] += slot_time[i];
}

/* "HEAD N MOREslow frames in T s, worst W ms, mean M ms, most in STAGE S ms, map MAP" (whole numbers and tenths:
 * no float printing needed) */
static void SumText (char *out, int size, const char *head, long first, const char *more, const aw_longsum_t *s,
	double span, const char *const *slot_name, int slots, const char *map)
{
	int i, top = -1, used;
	long tenths = span > 0 ? (long)(span * 10 + .5) : 0;
	for (i=0 ; i<slots ; i++)
		if (s->slot[i] > 0 && (top < 0 || s->slot[i] > s->slot[top]))
			top = i;
	used = snprintf (out, size, "Long frame run from f%ld %s: %d %sslow frame%s in %ld.%ld s, worst %ld ms, mean %ld ms",
		first, head, s->frames, more, s->frames == 1 ? "" : "s", tenths / 10, tenths % 10,
		(long)(s->worst * 1000 + .5), s->frames > 0 ? (long)(s->time * 1000 / s->frames + .5) : 0L);
	if (used < 0 || used >= size)
		return;
	if (top >= 0)
		used += snprintf (out + used, size - used, ", most in %s %ld ms", slot_name && slot_name[top] ? slot_name[top] : "?",
			(long)(s->slot[top] * 1000 + .5));
	else
		used += snprintf (out + used, size - used, ", no stage timed");
	if (used < 0 || used >= size)
		return;
	snprintf (out + used, size - used, ", map %s", map[0] ? map : "-");
}

int AW_LongFrameRun (aw_longrun_t *r, double now, double dt, long frame, int is_long, int asked, const char *map,
	const double *slot_time, const char *const *slot_name, int slots, char *line, int size)
{
	int i, whole = 0;
	if (line && size > 0)
		line[0] = 0;
	if (!r || dt <= 0)
		return 0;
	if (!map || !map[0])
		map = "-";
	if (!slot_time || slots < 0)
		slots = 0;
	if (slots > AW_LONGRUN_SLOTS)
		slots = AW_LONGRUN_SLOTS;
	/* the run ends after AW_LONGRUN_GAP_MS of frames under the line (a long frame's own time is not part of the gap),
	 * or at a long frame on another map; it gets a closing line when it counted a frame it did not print */
	if (r->frames)
	{
		double quiet = (is_long ? now - dt : now) - r->last_end;
		if (quiet * 1000 >= AW_LONGRUN_GAP_MS || (is_long && strncmp (map, r->map, sizeof(r->map) - 1)))
		{
			if (r->counted && line && size > 0)
				SumText (line, size, "ended", r->first, "", &r->run, r->last_end - r->start, slot_name, slots, r->map);
			memset (r, 0, sizeof(*r));
		}
	}
	if (!is_long)
		return 0;
	if (!r->frames)
	{	/* a new run: its first frame prints whole, as an isolated long frame always did */
		r->first = frame;
		r->start = now - dt;
		r->last_line = now;
		for (i=0 ; i<(int)sizeof(r->map) - 1 && map[i] ; i++)
			r->map[i] = map[i];
		r->map[i] = 0;
		whole = 1;
	}
	else if (asked || dt >= AW_LONGRUN_STANDOUT * r->run.worst)
		whole = 1;	/* "chim spikes MS" asked for it, or a hitch on top of the run */
	Add (&r->run, dt, slot_time, slots);
	r->frames++;
	r->last_end = now;
	if (whole)
		return 1;
	r->counted++;
	Add (&r->since, dt, slot_time, slots);
	if ((now - r->last_line) * 1000 >= AW_LONGRUN_EVERY_MS)
	{
		if (line && size > 0)
			SumText (line, size, "goes on", r->first, "more ", &r->since, now - r->last_line, slot_name, slots, r->map);
		memset (&r->since, 0, sizeof(r->since));
		r->last_line = now;
	}
	return 0;
}
