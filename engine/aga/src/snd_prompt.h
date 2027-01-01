/* SPDX-License-Identifier: GPL-2.0-or-later
 * snd_prompt.h: a short sound is heard a tenth of a second after it starts, however far ahead the sound is prepared
 * (SOUND-PROMPT-EFFECTS-LONG-LEAD-79, docs/AUDIO.md).
 *
 * The ring holds the finished sum of music, speech and effects, up to 1.3 seconds of it where the pictures come slowly,
 * and nothing can be added to a finished sum without adding its rounding and its clipping again. So what plays later
 * than a tenth of a second from now is kept a second time without the effects: the bed (music, speech, loops, the area
 * sounds), 32 KiB, in the ring's own format and places. There the ring is at every moment the bed plus the effects of
 * the table below. A new effect, or one that is stopped, has its stretch written again from the two. What plays sooner
 * is never written again: it is mixed in full and has no bed, so with the setting's 0.1 seconds and no slow frames
 * nothing here runs.
 *
 * An effect is a sound that does not loop, on one of the eight entity channels, and not a line of the Dialogue volume
 * (npc/, intro/): clicks, steps, hits, doors, cries. All times are sample pairs, as paintedtime. */
#ifndef SND_PROMPT_H
#define SND_PROMPT_H

/* What is known of an effect while any of it is still to be played. The first eight belong to the entity channels, in
 * their order; the others are sounds whose channel went to another one before they had been heard to their end. */
typedef struct {
	sfx_t	*sfx;			/* NULL: the place is free */
	int		start;			/* when its first sample plays, or would have played */
	int		from, until;	/* the part of it that lies over the bed */
	int		entnum, entchannel;
	short	leftvol, rightvol;	/* the channel's, as it was mixed last */
} prompt_voice_t;
#define PROMPT_VOICES	(MAX_DYNAMIC_CHANNELS*2)
#define PROMPT_NEVER	0x7fffffff

extern signed char	*snd_bed;		/* NULL: no memory, or not Paula's 8-bit ring */
extern int			snd_bed_from;	/* the running mix keeps the bed from here on; PROMPT_NEVER: nowhere */
extern prompt_voice_t	prompt_voices[PROMPT_VOICES];

void S_PromptInit (void);			/* takes the bed, once, when the sound starts (snd_dma.c) */
qboolean S_IsEffect (const channel_t *ch, const sfxcache_t *sc);	/* snd_mix.c */
qboolean S_PromptMixed (channel_t *ch, int time, int end);	/* CH lies over the bed from TIME to END or its own (snd_dma.c) */
void S_PaintAgain (int from, int until);	/* writes the ring from the bed and the table (snd_mix.c) */

#endif
