/* SPDX-License-Identifier: GPL-2.0-or-later
 * CONSOLE-LONG-FRAME-FLOOD-76: the "Long frame" lines of a run of slow frames (aw_longframe_rules.c
 * AW_LongFrameRun). An isolated long frame prints whole and nothing else (ARRIVAL-LONG-FRAME-DEV6-59); a run prints
 * its first frame whole, then a summary line every AW_LONGRUN_EVERY_MS and a closing line; a frame on another map,
 * a hitch of twice the run's worst and a frame "chim spikes MS" asked for print whole. The clock is the test's own;
 * every time is a multiple of 1/128 s, so the sums are exact and the boundaries are met exactly.
 */
#include <stdio.h>
#include <string.h>
#include "aw_longframe.h"

static const char *const names[3] = {"server", "screen", "ents"};
static aw_longrun_t run;
static double now;
static long number;
static char line[256];
static int failures, printed;

static void expect_int (const char *what, int got, int want)
{
	if (got != want)
	{
		printf ("FAIL %s: %d, expected %d\n", what, got, want);
		failures++;
	}
}

static void expect_line (const char *what, const char *want)
{
	if (strcmp (line, want))
	{
		printf ("FAIL %s:\n  got      \"%s\"\n  expected \"%s\"\n", what, line, want);
		failures++;
	}
}

/* one frame of MS milliseconds (its screen stage all of it but 1/128 s), ending now; returns whether it prints
 * whole; PRINTED counts the console lines it would give (two whole lines per long frame without file work, as the
 * Skaal Village console showed, and the run's line) */
static int frame_on (double ms, int asked, const char *map)
{
	double dt = ms / 1000, slot[3];
	int whole;
	slot[0] = 1.0 / 128;
	slot[1] = dt - 1.0 / 128;
	slot[2] = 0;
	now += dt;
	whole = AW_LongFrameRun (&run, now, dt, ++number, ms >= 500, asked, map, slot, names, 3, line, sizeof(line));
	printed += (line[0] ? 1 : 0) + (whole ? 2 : 0);
	return whole;
}

static int frame (double ms)
{
	return frame_on (ms, 0, "sl0112");
}

static void start (double at, long first)
{
	memset (&run, 0, sizeof(run));
	now = at;
	number = first - 1;
	printed = 0;
	line[0] = 0;
}

/* SHORT frames of MS each with no line from the run; returns the lines seen */
static int quiet (int n, double ms, const char *what)
{
	int i, lines = 0;
	for (i=0 ; i<n ; i++)
	{
		expect_int (what, frame (ms), 0);
		lines += line[0] != 0;
	}
	return lines;
}

int main (void)
{
	static const double cycle[4] = {625, 500, 750, 625};
	int i, summaries = 0, whole;

	/* 1. an isolated long frame (an arrival) prints whole, and nothing comes after it */
	start (200.0, 1);
	quiet (10, 125, "isolated: before");
	expect_int ("isolated: the long frame prints whole", frame (875), 1);
	expect_line ("isolated: no run line before it", "");
	expect_int ("isolated: frames after it give no line", quiet (40, 125, "isolated: after"), 0);
	expect_int ("isolated: a second one after the gap prints whole", frame (875), 1);
	expect_line ("isolated: and again no line", "");
	expect_int ("isolated: two long frames, two lines each, nothing more", printed, 4);

	/* 2. the Skaal Village case: 32 frames in a row of 500 to 750 ms (20 s), nearly all drawing. Before: two
	 * lines a frame, 64. Now: the first frame whole, a summary line every 5 s, a closing line: 6 */
	start (100.0, 362516);
	for (i=0 ; i<32 ; i++)
	{
		whole = frame (cycle[i % 4]);
		expect_int ("run: only its first frame prints whole", whole, i == 0);
		if (line[0])
		{
			summaries++;
			if (summaries == 1)
			{
				expect_int ("run: the first summary comes 5 s after the first frame, at its 9th", i, 8);
				expect_line ("run: the first summary",
					"Long frame run from f362516 goes on: 8 more slow frames in 5.0 s, worst 750 ms, mean 625 ms, "
					"most in screen 4938 ms, map sl0112");
			}
		}
	}
	expect_int ("run: three summaries in 20 s", summaries, 3);
	expect_int ("run: the gap's first 7 frames of 250 ms give no line", quiet (7, 250, "run: closing"), 0);
	expect_int ("run: the frame that completes 2 s without a long frame", frame (250), 0);
	expect_line ("run: the closing line has the whole run",
		"Long frame run from f362516 ended: 32 slow frames in 20.0 s, worst 750 ms, mean 625 ms, "
		"most in screen 19750 ms, map sl0112");
	expect_int ("run: 6 console lines instead of 64", printed, 6);
	expect_int ("run: the run is over", run.frames, 0);

	/* 3. most frames slow but not all in a row: one run, not one first frame after another */
	start (300.0, 1);
	for (i=0 ; i<16 ; i++)
	{
		expect_int ("mostly slow: only the first frame whole", frame (625), i == 0);
		frame (250);
	}
	expect_int ("mostly slow: one run", run.frames, 16);
	expect_int ("mostly slow: the first frame's two lines and a summary every 5 s (two in 14 s)", printed, 4);

	/* 4. the gap: a long frame within 2 s of the last one is the same run, at 2 s a new one */
	start (400.0, 1);
	frame (750);
	quiet (7, 250, "gap: 1.75 s");
	expect_int ("gap: 1.75 s after it, the same run", frame (750), 0);
	quiet (7, 250, "gap: 1.75 s again");
	expect_int ("gap: the frame that makes it 2 s", frame (250), 0);
	expect_line ("gap: closes the run",
		"Long frame run from f1 ended: 2 slow frames in 3.3 s, worst 750 ms, mean 750 ms, "
		"most in screen 1484 ms, map sl0112");
	expect_int ("gap: a long frame after it starts a new run, whole", frame (750), 1);
	expect_line ("gap: with no line of the old run", "");

	/* 5. another map (an arrival from the run's map) prints whole and starts a new run; the old run is closed
	 * first */
	start (500.0, 10);
	frame (625);
	frame (625);
	frame (625);
	expect_int ("map: a long frame on another map prints whole", frame_on (875, 0, "seyda"), 1);
	expect_line ("map: the old run's closing line comes before it",
		"Long frame run from f10 ended: 3 slow frames in 1.9 s, worst 625 ms, mean 625 ms, "
		"most in screen 1852 ms, map sl0112");
	expect_int ("map: the new run is the new map's", frame_on (625, 0, "seyda"), 0);
	expect_int ("map: its frames are counted", run.counted, 1);
	expect_int ("map: a frame with no map is another map", frame_on (625, 0, NULL), 1);

	/* 6. a hitch on top of the slow view prints whole: twice the run's worst so far or more */
	start (600.0, 1);
	frame (625);
	frame (625);
	expect_int ("hitch: 2 s on a run of 625 ms", frame (2000), 1);
	expect_int ("hitch: 2 s again is not twice the worst", frame (2000), 0);
	expect_int ("hitch: 4 s is", frame (4000), 1);
	expect_int ("hitch: just under twice it is not", frame (7992.1875), 0);

	/* 7. "chim spikes MS" keeps its per-frame lines: a frame it asked for prints whole and is not summed up; a run
	 * with nothing counted has no closing line */
	start (700.0, 1);
	for (i=0 ; i<12 ; i++)
		expect_int ("spikes: every frame asked for prints whole", frame_on (625, 1, "sl0112"), 1);
	expect_int ("spikes: no summary lines", printed, 24);
	expect_int ("spikes: and no closing line", quiet (8, 250, "spikes: after"), 0);
	start (710.0, 1);
	frame (625);
	expect_int ("spikes 700: a frame of 750 ms asked for", frame_on (750, 1, "sl0112"), 1);
	expect_int ("spikes 700: a frame of 625 ms counted", frame (625), 0);
	expect_int ("spikes 700: the closing line comes", quiet (8, 250, "spikes 700: after"), 1);

	/* 8. a line never runs past its buffer */
	{
		char small[24];
		static const double one[1] = {0.5};
		static const char *const longname[1] = {"a-stage-name-that-is-long"};
		aw_longrun_t r2;
		memset (&r2, 0, sizeof(r2));
		AW_LongFrameRun (&r2, 1.0, 0.625, 1, 1, 0, "a-map-name-longer-than-the-forty-characters-it-has", one, longname, 1, small, sizeof(small));
		AW_LongFrameRun (&r2, 1.625, 0.625, 2, 1, 0, "a-map-name-longer-than-the-forty-characters-it-has", one, longname, 1, small, sizeof(small));
		expect_int ("buffer: a map name is kept to its room", (int)strlen (r2.map), AW_LONGRUN_MAP - 1);
		expect_int ("buffer: and a long name is the same map", r2.counted, 1);
		AW_LongFrameRun (&r2, 4.0, 2.375, 3, 0, 0, "-", one, longname, 1, small, sizeof(small));
		expect_int ("buffer: the closing line is cut to its buffer", (int)strlen (small), (int)sizeof(small) - 1);
	}

	if (failures)
	{
		printf ("%d failures\n", failures);
		return 1;
	}
	printf ("long frame runs ok\n");
	return 0;
}
