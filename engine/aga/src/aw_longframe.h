/* SPDX-License-Identifier: GPL-2.0-or-later
 * CONSOLE-LONG-FRAME-FLOOD-76: the "Long frame" console lines of a run of slow frames (aw_spike.c AW_SpikeFrame).
 *
 * Every frame of AW_SPIKE_LONG_MS (500 ms) or more prints its "Long frame" lines (two or three) with "chim spikes"
 * off too, so a single slow frame names its cause (ARRIVAL-LONG-FRAME-DEV6-59). A view where every frame is slow
 * (photo mode without fog in Skaal Village: every frame 510 to 730 ms, nearly all of it drawing) printed them for
 * every frame and filled the console. The rule, in this one place (aw_longframe_rules.c AW_LongFrameRun):
 * - a long frame with no other long frame in the AW_LONGRUN_GAP_MS before it starts a run and prints whole, as
 *   before: an isolated long frame (an arrival) keeps all its lines and nothing is added to them;
 * - the run's next long frames are counted instead, and one summary line every AW_LONGRUN_EVERY_MS gives their
 *   count, worst and mean, the stage that took the most time in them and the map;
 * - inside a run a frame still prints whole when it ended on another map (an arrival: it starts a new run), when
 *   it took AW_LONGRUN_STANDOUT times the run's worst so far or more (a hitch on top of the slow view), or when
 *   "chim spikes MS" asked for it (the spike lines stay per frame);
 * - AW_LONGRUN_GAP_MS without a long frame ends the run: one closing line with the whole run's figures, when the
 *   run counted a frame it did not print.
 * No engine dependencies; host-tested (tests/aga_longframe_test.c).
 */
#ifndef AW_LONGFRAME_H
#define AW_LONGFRAME_H

#define AW_LONGRUN_GAP_MS		2000	/* a long frame within this of the run's last one belongs to the run */
#define AW_LONGRUN_EVERY_MS		5000	/* a run's summary line, at most this often */
#define AW_LONGRUN_STANDOUT		2		/* a frame this many times the run's worst so far prints whole */
#define AW_LONGRUN_SLOTS		48		/* the most stages a frame is timed in (aw_spike.c checks AW_SP_SLOTS fits) */
#define AW_LONGRUN_MAP			40

typedef struct
{
	int		frames;
	double	time, worst;				/* seconds */
	double	slot[AW_LONGRUN_SLOTS];		/* each stage's time in those frames */
} aw_longsum_t;

typedef struct
{
	int		frames;			/* the run's long frames, its first included; 0: no run */
	int		counted;		/* of them, counted without printing them */
	long	first;			/* the frame number of its first frame */
	double	start;			/* when its first frame started */
	double	last_end;		/* when its last long frame ended */
	double	last_line;		/* when it last printed (its first frame, a summary line) */
	char	map[AW_LONGRUN_MAP];
	aw_longsum_t	run;	/* every long frame of the run */
	aw_longsum_t	since;	/* the frames counted since its last line */
} aw_longrun_t;

/* One finished frame of DT seconds (DT > 0) that ended at NOW (seconds): IS_LONG it took AW_SPIKE_LONG_MS or more,
 * ASKED "chim spikes MS" prints it anyway, FRAME its number, MAP the map it ended on ("-" or NULL: none), SLOT_TIME
 * its SLOTS stage times in seconds, named SLOT_NAME. LINE gets the one line to print before the frame's own lines
 * (a summary or a closing line, without a newline; empty: none). Returns 1 when the frame's own "Long frame" lines
 * print whole, 0 when they do not (a frame under AW_SPIKE_LONG_MS, or one counted into the run). */
int AW_LongFrameRun (aw_longrun_t *r, double now, double dt, long frame, int is_long, int asked, const char *map,
	const double *slot_time, const char *const *slot_name, int slots, char *line, int size);

#endif
