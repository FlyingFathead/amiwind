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
// snd_dma.c -- main control for any streaming sound output device

#include "quakedef.h"

#ifdef _WIN32
#include "winquake.h"
#endif
#include "aw_tryalloc.h"
#include "snd_prompt.h"

void S_Play(void);
void S_PlayVol(void);
void S_SoundList(void);
void S_Update_();
void S_StopAllSounds(qboolean clear);
void S_StopAllSoundsC(void);

// =======================================================================
// Internal sound data & structures
// =======================================================================

channel_t   channels[MAX_CHANNELS];
int			total_channels;

int				snd_blocked = 0;
static qboolean	snd_ambient = 1;
qboolean		snd_initialized = false;

// pointer should go away
volatile dma_t  *shm = 0;
volatile dma_t sn;

vec3_t		listener_origin;
vec3_t		listener_forward;
vec3_t		listener_right;
vec3_t		listener_up;
vec_t		sound_nominal_clip_dist=1000.0;

int			soundtime;		// sample PAIRS
int		paintedtime;	// sample PAIRS


#define	MAX_SFX		512
sfx_t		*known_sfx;		// hunk allocated [MAX_SFX]
int			num_sfx;

sfx_t		*ambient_sfx[NUM_AMBIENTS];

int		desired_speed = 11025;
int		desired_bits = 16;

int sound_started=0;
qboolean aw_loading_music=false;
/* SOUND-MARKERS-58: the area sounds' own route beside the eight entity channels (aw_arealoop.c sets these at start;
 * NULL in the native mixer tests): the frame's choice of what is mixed, the silence of S_StopAllSounds, and a name slot
 * an area source holds */
void (*S_AreaUpdateHook)(const vec3_t listener,const vec3_t right);
void (*S_AreaSilenceHook)(void);
int (*S_AreaUsesHook)(const sfx_t *sfx);
/* CONSOLE-HOST-CHANNEL-FAST-73: every sound started is named to the step executor while a batch runs (aw_exec.c sets
 * it at a batch's start and clears it at its end; NULL otherwise and in the native mixer tests) */
void (*S_StartedHook)(const char *name);
/* DBG-SOUND-PLAY-LOG-74: dbg soundlog (aw_soundlog.c): every sound started and every fixed loop placed, NULL while
 * the log is off (the default) */
void (*S_LogHook)(int entnum,int entchannel,const char *name,const float *origin,float fvol,float attenuation,
                  int fixed);

cvar_t bgmvolume = {"bgmvolume", "1", true};
cvar_t volume = {"volume", "0.7", true};
cvar_t effectsvolume = {"effectsvolume", "0.75", true, false, .75f};
cvar_t dialoguevolume = {"dialoguevolume", "1", true, false, 1};

cvar_t nosound = {"nosound", "0"};
cvar_t precache = {"precache", "1"};
cvar_t loadas8bit = {"loadas8bit", "0"};
cvar_t bgmbuffer = {"bgmbuffer", "4096"};
cvar_t ambient_level = {"ambient_level", "0.3"};
cvar_t ambient_fade = {"ambient_fade", "100"};
cvar_t snd_noextraupdate = {"snd_noextraupdate", "0"};
cvar_t snd_show = {"snd_show", "0"};
cvar_t _snd_mixahead = {"_snd_mixahead", "0.1", true};	// the least prepared ahead; slow frames get more (S_MixLead)

/* SOUND-BREAKS-UP-LOW-FPS-79: what the time between two mixes of play asks for (S_MixLead), all in sample pairs */
#define MIX_FRAMES	32		/* the frames that count, in groups of four (docs/AUDIO.md has what 48 and 64 would give) */
static int		mix_gaps[MIX_FRAMES/4*2];	/* the longest gap between two mixes in a frame: the two longest of each group */
static int		mix_frame;		/* the running frame's place, 0 to 31 (S_Update ends a frame) */
static int		mix_gap;		/* the longest gap of the running frame so far */
static int		mix_last;		/* soundtime at the last mix of play ... */
static qboolean	mix_measured;	/* ... and whether there was one: a load, a film and a new clock begin again */
static int		mix_lead;		/* what is prepared ahead for these gaps, 0 to the ring less an eighth */
static unsigned	mix_started;	/* a bit per dynamic channel: started since the last mix, nothing of it painted yet */
static unsigned long	mix_late, mix_missed;	/* mixes that came too late, and the samples played again (soundinfo) */

/* SOUND-PROMPT-EFFECTS-LONG-LEAD-79: a short sound joins what is already prepared (snd_prompt.h) */
cvar_t aw_prompt_effects = {"aw_prompt_effects", "1", true, false, 1};	/* 0: after all that is prepared */
AW_RESIDENT_GROWS("the prepared sound without its effects (SOUND-PROMPT-EFFECTS-LONG-LEAD-79)",1,32768);
signed char		*snd_bed;
int				snd_bed_from = PROMPT_NEVER;
prompt_voice_t	prompt_voices[PROMPT_VOICES];
static qboolean	prompt_on;		/* the setting, taken over when a mix begins */
static int		prompt_from;	/* the bed and the table tell nothing of the ring before this */
static int		prompt_again;	/* a sound was taken out of the table: the ring is to be written again up to here */
static unsigned long	prompt_joined, prompt_mixed;	/* sounds that joined, samples written again for all (soundinfo) */
static int		prompt_least;	/* the least distance from the playing position to what was written again */

// ====================================================================
// User-setable variables
// ====================================================================


//
// Fake dma is a synchronous faking of the DMA progress used for
// isolating performance in the renderer.  The fakedma_updates is
// number of times S_Update() is called per second.
//

qboolean fakedma = false;
int fakedma_updates = 15;


void S_AmbientOff (void)
{
	snd_ambient = false;
}


void S_AmbientOn (void)
{
	snd_ambient = true;
}


void S_SoundInfo_f(void)
{
	int i;
	if (!sound_started || !shm)
	{
		Con_Printf ("sound system not started\n");
		return;
	}

    Con_Printf("%5d stereo\n", shm->channels - 1);
    Con_Printf("%5d samples\n", shm->samples);
    Con_Printf("%5d samplepos\n", shm->samplepos);
    Con_Printf("%5d samplebits\n", shm->samplebits);
    Con_Printf("%5d submission_chunk\n", shm->submission_chunk);
    Con_Printf("%5d speed\n", shm->speed);
    Con_Printf("0x%x dma buffer\n", (unsigned int)shm->buffer);
	Con_Printf("%5d total_channels\n", total_channels);
	Con_Printf("loading music: %d\n", aw_loading_music);
	if (shm->speed > 0)
		Con_Printf("mixer: %ld ms ready, least %ld, slow frames ask %ld; late %lu times, %lu ms played again\n",
			(paintedtime-soundtime)*1000L/shm->speed, (long)(_snd_mixahead.value*1000), mix_lead*1000L/shm->speed,
			mix_late, (unsigned long)((double)mix_missed*1000/shm->speed));
	if (shm->speed > 0 && !prompt_on)
		Con_Printf("effects: after all that is ready (%s)\n", snd_bed ? "aw_prompt_effects 0" : "no second copy of it");
	else if (shm->speed > 0)
		Con_Printf("effects: 100 ms after they start; %lu joined, %lu ms written again, %ld ms before it played at the least\n",
			prompt_joined, (unsigned long)((double)prompt_mixed*1000/shm->speed),
			(prompt_mixed ? prompt_least : shm->speed/10)*1000L/shm->speed);
    S_SceneVoiceReport();
	for (i=0; i<total_channels; ++i) {
		channel_t *ch=&channels[i];
		if (ch->sfx)
			Con_Printf("channel %d %s: gain %d L %d R %d pos %d\n",
				i,ch->sfx->name,ch->master_vol,ch->leftvol,ch->rightvol,(int)ch->pos);
	}
}


/*
================
S_Startup
================
*/

void S_Startup (void)
{
	int		rc;

	if (!snd_initialized)
		return;

	if (!fakedma)
	{
		rc = SNDDMA_Init();

		if (!rc)
		{
#ifndef	_WIN32
			Con_Printf("S_Startup: SNDDMA_Init failed.\n");
#endif
			sound_started = 0;
			return;
		}
	}

	sound_started = 1;
}


#ifdef AMIGA
static void S_LoadingDiskTick(void);
#endif
/*
================
S_Init
================
*/
void S_Init (void)
{

    /* Presentation progress must also run with -nosound or failed DMA. */
    aw_load_audio_tick = S_LoadingUpdate;
#ifdef AMIGA
    aw_load_disk_tick = S_LoadingDiskTick;   /* every file call of a load ticks it too (LOADING-PROGRESS-BAR-73) */
#endif
	Con_Printf("\nSound Initialization\n");

	if (COM_CheckParm("-nosound"))
		return;

	if (COM_CheckParm("-simsound"))
		fakedma = true;

	Cmd_AddCommand("play", S_Play);
	Cmd_AddCommand("playvol", S_PlayVol);
	Cmd_AddCommand("stopsound", S_StopAllSoundsC);
	Cmd_AddCommand("soundlist", S_SoundList);
	Cmd_AddCommand("soundinfo", S_SoundInfo_f);

	Cvar_RegisterVariable(&nosound);
	Cvar_RegisterVariable(&volume);
	Cvar_RegisterVariable(&precache);
	Cvar_RegisterVariable(&loadas8bit);
	Cvar_RegisterVariable(&bgmvolume);
	Cvar_RegisterVariable(&effectsvolume);
	Cvar_RegisterVariable(&dialoguevolume);
	Cvar_RegisterVariable(&bgmbuffer);
	Cvar_RegisterVariable(&ambient_level);
	Cvar_RegisterVariable(&ambient_fade);
	Cvar_RegisterVariable(&snd_noextraupdate);
	Cvar_RegisterVariable(&snd_show);
	Cvar_RegisterVariable(&_snd_mixahead);
	Cvar_RegisterVariable(&aw_prompt_effects);

	if (host_parms.memsize < 0x800000)
	{
		Cvar_Set ("loadas8bit", "1");
		Con_Printf ("loading all sounds as 8bit\n");
	}



	snd_initialized = true;

	S_Startup ();

	SND_InitScaletable ();

	known_sfx = Hunk_AllocName (MAX_SFX*sizeof(sfx_t), "sfx_t");
	num_sfx = 0;

// create a piece of DMA memory

	if (fakedma)
	{
		shm = (void *) Hunk_AllocName(sizeof(*shm), "shm");
		shm->splitbuffer = 0;
		shm->samplebits = 16;
		shm->speed = 22050;
		shm->channels = 2;
		shm->samples = 32768;
		shm->samplepos = 0;
		shm->soundalive = true;
		shm->gamealive = true;
		shm->submission_chunk = 1;
		shm->buffer = Hunk_AllocName(1<<16, "shmbuf");
	}

	Con_Printf ("Sound sampling rate: %i\n", shm->speed);
	S_PromptInit ();

	// provides a tick sound until washed clean

//	if (shm->buffer)
//		shm->buffer[4] = shm->buffer[5] = 0x7f;	// force a pop for debugging


	S_StopAllSounds (true);
}


// =======================================================================
// Shutdown sound engine
// =======================================================================

void S_Shutdown(void)
{
    S_CancelSceneVoice();

	if (!sound_started)
		return;

	if (shm)
		shm->gamealive = 0;

	if (!fakedma)
	{
		SNDDMA_Shutdown();
	}
	shm = 0;
	sound_started = 0;
	if (snd_bed)
		free (snd_bed);
	snd_bed = NULL;
}


// =======================================================================
// Load a sound
// =======================================================================

/*
==================
S_FindName

==================
*/
sfx_t *S_FindName (char *name)
{
	int		i;
	sfx_t	*sfx;

	/* A missing, too long or table-full name is a sound that does not play,
	 * never a stopped program: `play` takes any typed name and the table is
	 * never emptied during a session (ENGINE-SOUND-NAME-SYSERROR-35). Every
	 * caller handles NULL as it does with nosound. */
	if (!name || !name[0])
		return NULL;

	if (Q_strlen(name) >= MAX_QPATH)
	{
		Con_Printf ("Sound name too long (at most %d characters)\n", MAX_QPATH - 1);
		return NULL;
	}

// see if already loaded
	for (i=0 ; i < num_sfx ; i++)
		if (!Q_strcmp(known_sfx[i].name, name))
		{
			return &known_sfx[i];
		}

	if (num_sfx == MAX_SFX)
	{
		/* AUDIO-SFX-NAME-TABLE-FULL-58: the table is never emptied in a session, so
		 * once MAX_SFX different sounds have played a new one would be refused. Reuse
		 * the name slot of a sound nothing holds any more: its cached data freed, no
		 * channel playing it, not a level precache, not kept (S_KeepSound). Slots are
		 * tried oldest name first (a cursor that goes round the table). */
		static int cursor;
		int n;
		for (n = 0 ; n < MAX_SFX ; n++)
		{
			sfx = &known_sfx[(cursor + n) % MAX_SFX];
			if (S_SfxFree (sfx))
			{
				cursor = (int)(sfx - known_sfx + 1) % MAX_SFX;
				memset (sfx, 0, sizeof(*sfx));
				strcpy (sfx->name, name);
				return sfx;
			}
		}
		Con_Printf ("Sound table full (%d names, none free): %s is not played\n", MAX_SFX, name);
		return NULL;
	}

	sfx = &known_sfx[i];
	strcpy (sfx->name, name);

	num_sfx++;

	return sfx;
}

/* S_KeepSound: a holder that keeps the pointer past the current sound (the
 * temp-entity sounds, the spell effects, the ambients) marks it, so its name
 * slot is never handed to another sound. */
void S_KeepSound (sfx_t *sfx)
{
	if (sfx)
		sfx->keep = 1;
}

/* A name slot another sound may take: nothing points at it any more. */
qboolean S_SfxFree (sfx_t *sfx)
{
	int i;
	if (sfx->keep || Cache_Check (&sfx->cache))
		return false;
	for (i = 0 ; i < total_channels ; i++)
		if (channels[i].sfx == sfx)
			return false;
	for (i = 0 ; i < PROMPT_VOICES ; i++)
		if (prompt_voices[i].sfx == sfx && prompt_voices[i].until > soundtime)
			return false;	/* still to be heard */
	for (i = 0 ; i < MAX_SOUNDS ; i++)
		if (cl.sound_precache[i] == sfx)
			return false;
	if (S_AreaUsesHook && S_AreaUsesHook (sfx))	/* an area source keeps it (SOUND-MARKERS-58) */
		return false;
	return true;
}


/*
==================
S_TouchSound

==================
*/
void S_TouchSound (char *name)
{
	sfx_t	*sfx;

	if (!sound_started)
		return;

	sfx = S_FindName (name);
	if (sfx)
		Cache_Check (&sfx->cache);
}

/*
==================
S_PrecacheSound

==================
*/
sfx_t *S_PrecacheSound (char *name)
{
	sfx_t	*sfx;

	if (!sound_started || nosound.value)
		return NULL;

	sfx = S_FindName (name);
	if (!sfx)
		return NULL;

// cache it in
	if (precache.value)
		S_LoadSound (sfx);

	return sfx;
}


//=============================================================================

/*
=================
SND_PickChannel
=================
*/
channel_t *SND_PickChannel(int entnum, int entchannel)
{
    int ch_idx;
    int first_to_die;
    int life_left;

// Check for replacement sound, or find the best one to replace
    first_to_die = -1;
    life_left = 0x7fffffff;
    for (ch_idx=NUM_AMBIENTS ; ch_idx < NUM_AMBIENTS + MAX_DYNAMIC_CHANNELS ; ch_idx++)
    {
		if (entchannel != 0		// channel 0 never overrides
		&& channels[ch_idx].entnum == entnum
		&& (channels[ch_idx].entchannel == entchannel || entchannel == -1) )
		{	// allways override sound from same entity
			first_to_die = ch_idx;
			break;
		}

		// don't let monster sounds override player sounds
		if (channels[ch_idx].entnum == cl.viewentity && entnum != cl.viewentity && channels[ch_idx].sfx)
			continue;

		if (channels[ch_idx].end - paintedtime < life_left)
		{
			life_left = channels[ch_idx].end - paintedtime;
			first_to_die = ch_idx;
		}
   }

	if (first_to_die == -1)
		return NULL;

	if (channels[first_to_die].sfx) {
        /* a replaced channel ends its own voice; entnum -1 (no entity) has none and would end them all */
        if (channels[first_to_die].entnum >= 0)
            AW_SpeechStop(channels[first_to_die].entnum,channels[first_to_die].entchannel);
        channels[first_to_die].sfx = NULL;
    }

    return &channels[first_to_die];
}

/*
=================
SND_Spatialize
=================
*/
void SND_Spatialize(channel_t *ch)
{
    vec_t dot;
    vec_t ldist, rdist, dist;
    vec_t lscale, rscale, scale;
    vec3_t source_vec;
	sfx_t *snd;

// anything coming from the view entity will allways be full volume
	if (ch->entnum == cl.viewentity)
	{
		ch->leftvol = ch->master_vol;
		ch->rightvol = ch->master_vol;
		return;
	}

// calculate stereo seperation and distance attenuation

	snd = ch->sfx;
	VectorSubtract(ch->origin, listener_origin, source_vec);

	dist = VectorNormalize(source_vec) * ch->dist_mult;

//	dot = DotProduct(listener_right, source_vec);
	dot = listener_right[0] * source_vec[0] +
	      listener_right[1] * source_vec[1] +
	      listener_right[2] * source_vec[2];

	if (shm->channels == 1)
	{
		rscale = 1.0;
		lscale = 1.0;
	}
	else
	{
		rscale = 1.0 + dot;
		lscale = 1.0 - dot;
	}

// add in distance effect
	scale = (1.0 - dist) * rscale;
	ch->rightvol = (int) (ch->master_vol * scale);
	if (ch->rightvol < 0)
		ch->rightvol = 0;

	scale = (1.0 - dist) * lscale;
	ch->leftvol = (int) (ch->master_vol * scale);
	if (ch->leftvol < 0)
		ch->leftvol = 0;
}


// =======================================================================
// Effects that join what is already prepared (snd_prompt.h)
// =======================================================================

/* The bed, once, when the sound starts. Without it every sound joins after all that is prepared. */
void S_PromptInit (void)
{
#ifdef AMIGA
	extern int	using_ahi;

	if (snd_bed || using_ahi || shm->samplebits != 8 || shm->channels != 2)
		return;
	snd_bed = (signed char *)AW_TryMalloc (shm->samples);
	if (!snd_bed)
		Con_Printf ("Sound effects start after all that is ready: no %d bytes for its second copy\n", shm->samples);
#endif
}

/* The table and the bed tell nothing of the ring before TIME: the setting was switched, or the ring cleared (0). */
static void S_PromptForget (int time)
{
	Q_memset (prompt_voices, 0, sizeof(prompt_voices));
	prompt_from = time;
	prompt_again = 0;
}

/* V's channel goes on with another sound, or with this one after a break: what is prepared of V keeps a place of its own
 * until it has been heard. */
static void S_PromptLeave (prompt_voice_t *v)
{
	prompt_voice_t	*left, *to = prompt_voices+MAX_DYNAMIC_CHANNELS;

	if (v->sfx && v->until > soundtime)
	{
		for (left=to ; left<prompt_voices+PROMPT_VOICES ; left++)
		{
			if (!left->sfx)
			{
				to = left;
				break;
			}
			if (left->until < to->until)
				to = left;	/* none free: the one that is nearest its end */
		}
		*to = *v;
	}
	v->sfx = NULL;
}

/* Channel CH goes into the table from TIME to END, or to its own end: it is over then, and the channel free, as when it
 * is mixed. Returns whether any of it lies there. */
qboolean S_PromptMixed (channel_t *ch, int time, int end)
{
	prompt_voice_t	*v = &prompt_voices[ch-channels-NUM_AMBIENTS];
	qboolean		some = ch->end > time;

	if (ch->end < end)
		end = ch->end;
	if (some)
	{
		if (v->sfx != ch->sfx || v->start != time-ch->pos)
		{	/* another sound, or the same one after a stretch that was missed or not audible */
			S_PromptLeave (v);
			v->sfx = ch->sfx;
			v->start = time-ch->pos;
			v->from = time;
		}
		v->until = end;
		v->entnum = ch->entnum;
		v->entchannel = ch->entchannel;
		v->leftvol = ch->leftvol;
		v->rightvol = ch->rightvol;
		ch->pos += end-time;
	}
	if (ch->end <= end)
		ch->sfx = NULL;
	return some;
}

/* What is prepared of V is not to be heard: the next mix writes its stretch again without it. */
static void S_PromptDrop (prompt_voice_t *v)
{
	if (v->sfx && v->until > prompt_again)
		prompt_again = v->until;
	v->sfx = NULL;
}

/* The sounds of ENTNUM's ENTCHANNEL whose channel went to another sound before they had been heard to their end. */
static void S_PromptDropLeft (int entnum, int entchannel)
{
	prompt_voice_t	*v;

	for (v=prompt_voices+MAX_DYNAMIC_CHANNELS ; v<prompt_voices+PROMPT_VOICES ; v++)
		if (v->sfx && v->entnum == entnum && v->entchannel == entchannel)
			S_PromptDrop (v);
}

/* A new sound of ENTNUM's ENTCHANNEL gets channel CH (still as the sound before it left it). One that it replaces ends
 * where the new one begins; the prepared part of any other is heard to its end, as ever. */
static void S_PromptTake (const channel_t *ch, int entnum, int entchannel)
{
	prompt_voice_t	*v = &prompt_voices[ch-channels-NUM_AMBIENTS];

	if (entchannel)
	{
		if (ch->entnum == entnum && (ch->entchannel == entchannel || entchannel == -1))
			S_PromptDrop (v);
		S_PromptDropLeft (entnum, entchannel);
	}
	S_PromptLeave (v);
}

/* A mix begins: the sounds that were started since the last one join a tenth of a second from now, the stopped ones end
 * there. Before the music behind them is mixed: a long stretch of it can take a slow machine more than that tenth. */
static void S_PromptMix (qboolean play)
{
	extern void AW_SpeechShiftVoice(int,int,int);
	channel_t	*ch;
	sfxcache_t	*sc;
	qboolean	on = snd_bed && aw_prompt_effects.value;
	int			i, join, again, end, left;

	if (on != prompt_on)
	{
		prompt_on = on;
		S_PromptForget (paintedtime);
	}
	snd_bed_from = PROMPT_NEVER;
	if (!on)
		return;
	join = snd_bed_from = soundtime+shm->speed/10;
	if (join < prompt_from)
		join = prompt_from;
	again = prompt_again;
	prompt_again = 0;
	if (join >= paintedtime)
		return;		/* no more than that is ready: they begin after it */
	for (i=0, ch=channels+NUM_AMBIENTS ; play && i<MAX_DYNAMIC_CHANNELS ; i++, ch++)
	{
		if (!(mix_started & (1U<<i)) || !ch->sfx || (!ch->leftvol && !ch->rightvol))
			continue;
		sc = S_LoadSound (ch->sfx);
		if (!sc || !S_IsEffect (ch, sc))
			continue;
		mix_started &= ~(1U<<i);
		ch->end = join+sc->length-ch->pos;
		if (ch->entnum >= 0)
			AW_SpeechShiftVoice (ch->entnum, ch->entchannel, join-paintedtime);
		S_PromptMixed (ch, join, paintedtime);
		if (prompt_voices[i].until > again)
			again = prompt_voices[i].until;
		prompt_joined++;
	}
	if (again <= join)
		return;
	end = join+shm->speed/40;
	S_PaintAgain (join, end < again ? end : again);
	left = join-soundtime;
#ifdef AMIGA
	left = join-SNDDMA_GetSamples ();	/* its nearest samples are written: how near were they? */
#endif
	if (!prompt_mixed || left < prompt_least)
		prompt_least = left;
	prompt_mixed += again-join;
	if (end < again)
		S_PaintAgain (end, again);
}

// =======================================================================
// Start a sound effect
// =======================================================================

void S_StartSound(int entnum, int entchannel, sfx_t *sfx, vec3_t origin, float fvol, float attenuation)
{
	channel_t *target_chan, *check;
	sfxcache_t	*sc;
	int		vol;
	int		ch_idx;
	int		skip;

	if (!sound_started)
		return;

	if (!sfx)
		return;
	if (S_StartedHook)
		S_StartedHook (sfx->name);	// a batch step's trace names it (aw_exec.c; SFX-ALL-MAPPED-73)
	if (S_LogHook)
		S_LogHook (entnum, entchannel, sfx->name, origin, fvol, attenuation, 0);	// dbg soundlog (DBG-SOUND-PLAY-LOG-74)

	if (nosound.value)
		return;

	vol = fvol*255;

// pick a channel to play on
	target_chan = SND_PickChannel(entnum, entchannel);
	if (!target_chan)
		return;
	S_PromptTake (target_chan, entnum, entchannel);

// spatialize
	memset (target_chan, 0, sizeof(*target_chan));
	VectorCopy(origin, target_chan->origin);
	target_chan->dist_mult = attenuation / sound_nominal_clip_dist;
	target_chan->master_vol = vol;
	target_chan->entnum = entnum;
	target_chan->entchannel = entchannel;
	SND_Spatialize(target_chan);

	if (!target_chan->leftvol && !target_chan->rightvol)
		return;		// not audible at all

// new channel
	sc = S_LoadSound (sfx);
	if (!sc)
	{
		target_chan->sfx = NULL;
		return;		// couldn't load the sound's data
	}

	target_chan->sfx = sfx;
	target_chan->pos = 0.0;
    target_chan->end = paintedtime + sc->length;

// if an identical sound has also been started this frame, offset the pos
// a bit to keep it from just making the first one louder
	check = &channels[NUM_AMBIENTS];
    for (ch_idx=NUM_AMBIENTS ; ch_idx < NUM_AMBIENTS + MAX_DYNAMIC_CHANNELS ; ch_idx++, check++)
    {
		if (check == target_chan)
			continue;
		if (check->sfx == sfx && !check->pos)
		{
			skip = rand () % (int)(0.1*shm->speed);
			if (skip >= target_chan->end)
				skip = target_chan->end - 1;
			target_chan->pos += skip;
			target_chan->end -= skip;
			break;
		}

	}
    /* the samples too: a voice line without an envelope beside it gets one from them (NPC-TALK-MOUTH-STILL-69) */
    {extern void AW_SpeechStartPcm(int,int,const char *,int,int,int,int,const void *,int);
     AW_SpeechStartPcm(entnum,entchannel,sfx->name,paintedtime,sc->length,shm->speed,(int)target_chan->pos,sc->data,sc->width);}
    mix_started |= 1U << (int)(target_chan - channels - NUM_AMBIENTS);	/* its real start is the next mix (S_LateStarts) */
}

void S_StopSound(int entnum, int entchannel)
{
	int i;
	/* -1 means "every voice" to AW_SpeechStop: a sound of no entity has none (AUDIO-MAGIC-STOPS-SPEECH-54) */
	if (entnum >= 0) {
		AW_SpeechStop(entnum,entchannel);
	}
	S_PromptDropLeft (entnum, entchannel);

	for (i=NUM_AMBIENTS ; i<NUM_AMBIENTS + MAX_DYNAMIC_CHANNELS ; i++)
	{
		if (channels[i].entnum == entnum
			&& channels[i].entchannel == entchannel)
		{
			channels[i].end = 0;
			channels[i].sfx = NULL;
			S_PromptDrop (&prompt_voices[i-NUM_AMBIENTS]);
			return;
		}
	}
}

/* AmiWind: move a playing sound (a looping magic bolt that flies); S_Update respatializes every channel each frame */
void S_MoveSound(int entnum, int entchannel, vec3_t origin)
{
	int i;
	for (i=NUM_AMBIENTS ; i<NUM_AMBIENTS + MAX_DYNAMIC_CHANNELS ; i++)
		if (channels[i].sfx && channels[i].entnum == entnum && channels[i].entchannel == entchannel)
			VectorCopy(origin, channels[i].origin);
}

void S_StopAllSounds(qboolean clear)
{
	int		i;
    if(!S_PreserveSceneVoice())S_CancelSceneVoice();
    AW_SpeechStop(-1,-1);

	if (!sound_started)
		return;

	total_channels = MAX_DYNAMIC_CHANNELS + NUM_AMBIENTS;	// no statics

	for (i=0 ; i<MAX_CHANNELS ; i++)
		if (channels[i].sfx)
			channels[i].sfx = NULL;

	Q_memset(channels, 0, MAX_CHANNELS * sizeof(channel_t));
	mix_started = 0;
	for (i=0 ; i<PROMPT_VOICES ; i++)
		S_PromptDrop (&prompt_voices[i]);
	if (S_AreaSilenceHook)
		S_AreaSilenceHook ();	/* the area loops' channels too (their sources stay: SOUND-MARKERS-58) */

	if (clear && !aw_loading_music)
		S_ClearBuffer ();
}

void S_StopAllSoundsC (void)
{
    S_CancelSceneVoice();
	S_StopAllSounds (true);
}

void S_ClearBuffer (void)
{
	int		clear;

#ifdef _WIN32
	if (!sound_started || !shm || (!shm->buffer && !pDSBuf))
#else
	if (!sound_started || !shm || !shm->buffer)
#endif
		return;

	if (shm->samplebits == 8)
#ifdef AMIGA
		clear = 0;
#else
		clear = 0x80;
#endif
	else
		clear = 0;

#ifdef _WIN32
	if (pDSBuf)
	{
		DWORD	dwSize;
		DWORD	*pData;
		int		reps;
		HRESULT	hresult;

		reps = 0;

		while ((hresult = pDSBuf->lpVtbl->Lock(pDSBuf, 0, gSndBufSize, &pData, &dwSize, NULL, NULL, 0)) != DS_OK)
		{
			if (hresult != DSERR_BUFFERLOST)
			{
				Con_Printf ("S_ClearBuffer: DS::Lock Sound Buffer Failed\n");
				S_Shutdown ();
				return;
			}

			if (++reps > 10000)
			{
				Con_Printf ("S_ClearBuffer: DS: couldn't restore buffer\n");
				S_Shutdown ();
				return;
			}
		}

		Q_memset(pData, clear, shm->samples * shm->samplebits/8);

		pDSBuf->lpVtbl->Unlock(pDSBuf, pData, dwSize, NULL, 0);

	}
	else
#endif
	{
		Q_memset(shm->buffer, clear, shm->samples * shm->samplebits/8);
	}
	if (snd_bed)
		Q_memset (snd_bed, 0, shm->samples);
	S_PromptForget (0);
}


/*
=================
S_StaticSound
=================
*/
void S_StaticSound (sfx_t *sfx, vec3_t origin, float vol, float attenuation)
{
	channel_t	*ss;
	sfxcache_t		*sc;

	if (!sfx)
		return;
	if (S_LogHook)	// dbg soundlog: a map's fixed loop, its volume and falloff as the mixer reads them (below)
		S_LogHook (0, 0, sfx->name, origin, vol / 255.0f, attenuation / 64.0f, 1);

	if (total_channels == MAX_CHANNELS)
	{
		Con_Printf ("total_channels == MAX_CHANNELS\n");
		return;
	}

	ss = &channels[total_channels];
	total_channels++;

	sc = S_LoadSound (sfx);
	if (!sc)
		return;

	if (sc->loopstart == -1)
	{
		Con_Printf ("Sound %s not looped\n", sfx->name);
		return;
	}

	ss->sfx = sfx;
	VectorCopy (origin, ss->origin);
    /* Keep emitter gain intact: ship-wave attenuation is baked once from the
     * original recording by the converter, never compounded in this mixer. */
	ss->master_vol = vol;
	ss->dist_mult = (attenuation/64) / sound_nominal_clip_dist;
    ss->end = paintedtime + sc->length;

	SND_Spatialize (ss);
}


//=============================================================================

/*
===================
S_UpdateAmbientSounds
===================
*/
void S_UpdateAmbientSounds (void)
{
	mleaf_t		*l;
	float		vol;
	int			ambient_channel;
	channel_t	*chan;

	if (!snd_ambient)
		return;

// calc ambient sound levels
	if (!cl.worldmodel)
		return;

	l = Mod_PointInLeaf (listener_origin, cl.worldmodel);
	if (!l || !ambient_level.value)
	{
		for (ambient_channel = 0 ; ambient_channel< NUM_AMBIENTS ; ambient_channel++)
			channels[ambient_channel].sfx = NULL;
		return;
	}

	for (ambient_channel = 0 ; ambient_channel< NUM_AMBIENTS ; ambient_channel++)
	{
		chan = &channels[ambient_channel];
		chan->sfx = ambient_sfx[ambient_channel];

		vol = ambient_level.value * l->ambient_sound_level[ambient_channel];
		if (vol < 8)
			vol = 0;

	// don't adjust volume too fast
		if (chan->master_vol < vol)
		{
			chan->master_vol += host_frametime * ambient_fade.value;
			if (chan->master_vol > vol)
				chan->master_vol = vol;
		}
		else if (chan->master_vol > vol)
		{
			chan->master_vol -= host_frametime * ambient_fade.value;
			if (chan->master_vol < vol)
				chan->master_vol = vol;
		}

		chan->leftvol = chan->rightvol = chan->master_vol;
	}
}


/*
============
S_Update

Called once each time through the main loop
============
*/
void S_Update(vec3_t origin, vec3_t forward, vec3_t right, vec3_t up)
{
	int			i, j;
	int			total;
	channel_t	*ch;
	channel_t	*combine;

	if(AW_MovieDebugActive()){S_Update_();return;}
	if (!sound_started || (snd_blocked > 0))
		return;

	VectorCopy(origin, listener_origin);
	VectorCopy(forward, listener_forward);
	VectorCopy(right, listener_right);
	VectorCopy(up, listener_up);

// update general area ambient sound sources
	/* Ambient loops come from converted Morrowind data in a later checkpoint. */

	combine = NULL;

// update spatialization for static and dynamic sounds
	ch = channels+NUM_AMBIENTS;
	for (i=NUM_AMBIENTS ; i<total_channels; i++, ch++)
	{
		if (!ch->sfx)
			continue;
		SND_Spatialize(ch);         // respatialize channel
		if (!ch->leftvol && !ch->rightvol)
			continue;

	// try to combine static sounds with a previous channel of the same
	// sound effect so we don't mix five torches every frame

		if (i >= MAX_DYNAMIC_CHANNELS + NUM_AMBIENTS)
		{
		// see if it can just use the last one
			if (combine && combine->sfx == ch->sfx)
			{
				combine->leftvol += ch->leftvol;
				combine->rightvol += ch->rightvol;
				ch->leftvol = ch->rightvol = 0;
				continue;
			}
		// search for one
			combine = channels+MAX_DYNAMIC_CHANNELS + NUM_AMBIENTS;
			for (j=MAX_DYNAMIC_CHANNELS + NUM_AMBIENTS ; j<i; j++, combine++)
				if (combine->sfx == ch->sfx)
					break;

			if (j == total_channels)
			{
				combine = NULL;
			}
			else
			{
				if (combine != ch)
				{
					combine->leftvol += ch->leftvol;
					combine->rightvol += ch->rightvol;
					ch->leftvol = ch->rightvol = 0;
				}
				continue;
			}
		}


	}

//
// debugging output
//
	if (snd_show.value)
	{
		total = 0;
		ch = channels;
		for (i=0 ; i<total_channels; i++, ch++)
			if (ch->sfx && (ch->leftvol || ch->rightvol) )
			{
				//Con_Printf ("%3i %3i %s\n", ch->leftvol, ch->rightvol, ch->sfx->name);
				total++;
			}

		Con_Printf ("----(%i)----\n", total);
	}

	/* SOUND-MARKERS-58: what the area loops mix this frame (the loudest at the listener; aw_arealoop.c) */
	if (S_AreaUpdateHook)
		S_AreaUpdateHook (listener_origin, listener_right);

// mix some sound
	S_Update_();

	/* the frame's last mix: the next gap belongs to the next frame (a load and a film measure none) */
	if (mix_gap)
	{
		int	*two = mix_gaps + (mix_frame>>2)*2;

		if (!(mix_frame & 3))
			two[0] = two[1] = 0;	/* a new group takes the oldest one's place */
		if (mix_gap > two[0])
		{
			two[1] = two[0];
			two[0] = mix_gap;
		}
		else if (mix_gap > two[1])
			two[1] = mix_gap;
		mix_frame = (mix_frame+1) % MIX_FRAMES;
		mix_gap = 0;
	}
}

void GetSoundtime(void)
{
#ifdef AMIGA
    int samples = SNDDMA_GetSamples();
    if(samples<soundtime){
        /* Device/time reset or the ring-aligned long-session epoch rollover:
         * old channel deadlines and queued PCM belong to the previous clock. */
        paintedtime=samples;
        mix_measured=false;
        S_CancelSceneVoice();
        S_StopAllSounds(false);
        S_ClearBuffer();
    }
    soundtime=samples;
#else
	int		samplepos;
	static	int		buffers;
	static	int		oldsamplepos;
	int		fullsamples;

	fullsamples = shm->samples / shm->channels;

// it is possible to miscount buffers if it has wrapped twice between
// calls to S_Update.  Oh well.
#ifdef __sun__
	soundtime = SNDDMA_GetSamples();
#else
	samplepos = SNDDMA_GetDMAPos();


	if (samplepos < oldsamplepos)
	{
		buffers++;					// buffer wrapped

		if (paintedtime > 0x40000000)
		{	// time to chop things off to avoid 32 bit limits
			buffers = 0;
			paintedtime = fullsamples;
            S_CancelSceneVoice();
			S_StopAllSounds (true);
		}
	}
	oldsamplepos = samplepos;

	soundtime = buffers*fullsamples + samplepos/shm->channels;
#endif
#endif
}

/* LOAD-STALL-SESSIONS-59: host.c points it at the remote state heartbeat (aw_remote.c), so long
 * work inside one frame keeps the test session's state file current. NULL in native tests. */
void (*S_ExtraUpdateHook)(void);
void S_ExtraUpdate (void)
{
	if (S_ExtraUpdateHook)
		S_ExtraUpdateHook ();

#ifdef _WIN32
	IN_Accumulate ();
#endif

	if (snd_noextraupdate.value)
		return;		// don't pollute timings
	S_Update_();
}

/* The loader calls this on the main task between bounded reads/decode batches.
 * Music has its own FILE/buffers; detached speech owns a bounded PCM copy.
 * Never load an SFX cache here:
 * that could replace a model's live temporary hunk allocation. */
static void load_trace(char why);
/* LOADING-PROGRESS-BAR-73: the loading screen's bar (aw_ui.c AW_LoadBarWork, set by screen.c SCR_Init; NULL without
 * it): the step now running and one tick of the load's own work (a read slice, an entity) per call, 0 for a step
 * reached (S_LoadingMark) */
void (*aw_load_bar)(const char *phase,int work);
static int servicing;   /* inside S_LoadingUpdate: the music's own reads and the redraw tick nothing */
void S_LoadingUpdate(void)
{
    static double previous;
    double now;
    if(!aw_loading_music || servicing)load_trace(!aw_loading_music?'m':'s');
    if(!aw_loading_music || servicing)return;
    if(aw_load_bar)aw_load_bar(aw_load_phase,1);
    if(!sound_started || snd_blocked)load_trace('b');
    servicing=1;
    if(sound_started && !snd_blocked){
        now=Sys_FloatTime();
        if(now>=previous && now-previous<0.02)load_trace('t');
        if(!(now>=previous && now-previous<0.02)){
            previous=now;
            CDAudio_Update();S_Update_();
        }
    }
    SCR_LoadingUpdate();
    servicing=0;
}
#ifdef AMIGA
/* LOADING-PROGRESS-BAR-73 (aw_spike.h aw_load_disk_tick): a file lookup, open, read or seek under the loading plaque is
 * one tick of the load, as a read slice is; outside S_LoadingUpdate only (not the music's own reads), and nothing out of
 * a load */
static void S_LoadingDiskTick(void){if(aw_loading_music && !servicing)S_LoadingUpdate();}
#endif

/* AUDIO-LOAD-29: the mixer during a load (the music must never crackle through
 * one). From SCR_BeginLoadingPlaque to SCR_EndLoadingPlaque: the updates, the
 * longest gap between two, and the updates that came after the DMA had passed
 * the mixed sound (the samples it then played again: the crackle). One line
 * at the end of every load (S_LoadingReport), so a load that starves the
 * mixer is seen in any emulator's log, not only by ear. */
static double load_last_mix, load_longest;
static unsigned long load_updates, load_late, load_missed;
static int load_open;	/* a load is being measured: the plaque can begin again inside one load */
static unsigned long load_silent;	/* AW_MusicSilentSpans at the start: a music block that ran dry in the load */
/* The step of a map load now running: set by the server and client load steps (sv_main.c, cl_parse.c), named in the
 * "Loading audio" line at both ends of the longest gap, where the music waited. */
const char *aw_load_phase = "";
static const char *load_mix_phase,*load_gap_from,*load_gap_to;
/* The ticks and updates of a load, kept in a ring with their time and step: a gap over LOAD_TRACE_MS is printed
 * tick by tick at the report, with why each tick did not feed the mixer (m: no load music, s: a tick inside a tick,
 * b: sound blocked or not started, t: under 20 ms since the last, U: an update, p: a frame step reached). */
#define LOAD_TRACE 128
#define LOAD_TRACE_MS 150
static struct {double at;const char *phase;char why;} load_ring[LOAD_TRACE],load_gap_copy[40];
static unsigned long load_ring_n;
static int load_gap_n;
static double load_gap_start,load_gap_end;
/* the intro movie inside a load: its time and the music's silent spans while it plays are left out (S_Update_) */
static int load_in_movie;
static double load_movie_from,load_movie_seconds;
static unsigned long load_movie_silent;
/* the ring's entries since GAP_START (the last update): the ticks inside the new longest gap, kept before the rest of
 * the load writes over them */
static void load_keep_gap(double gap_start)
{
    unsigned long i=load_ring_n>LOAD_TRACE?load_ring_n-LOAD_TRACE:0;
    load_gap_n=0;
    for(;i<load_ring_n && load_gap_n<40;i++)
        if(load_ring[i%LOAD_TRACE].at>=gap_start-0.0005)load_gap_copy[load_gap_n++]=load_ring[i%LOAD_TRACE];
}
static void load_trace(char why);
/* A step of the frame or of the map load reached (host.c, sv_main.c, cl_parse.c, host_cmd.c): a trace line 'p' with
 * the step now set, without feeding the mixer; the loading bar's step starts there too (LOADING-PROGRESS-BAR-73). */
void S_LoadingMark(void){load_trace('p');if(aw_load_bar)aw_load_bar(aw_load_phase,0);}
static void load_trace(char why)
{
    if(!load_open)return;
    load_ring[load_ring_n%LOAD_TRACE].at=Sys_FloatTime();
    load_ring[load_ring_n%LOAD_TRACE].phase=aw_load_phase;
    load_ring[load_ring_n%LOAD_TRACE].why=why;
    load_ring_n++;
}

void S_LoadingBegin(void)
{
    if(load_open)return;
    load_open=1;
    load_last_mix=Sys_FloatTime();load_longest=0;load_updates=load_late=load_missed=0;
    load_silent=AW_MusicSilentSpans();
    aw_load_phase="plaque";load_mix_phase=load_gap_from=load_gap_to=aw_load_phase;
    load_ring_n=0;load_gap_n=0;load_gap_start=load_gap_end=load_last_mix;
    load_in_movie=0;load_movie_seconds=0;
}

void S_LoadingReport(void)
{
    int open=load_open,i;
    char movie_note[96];
    load_open=0;
    if(!open || !sound_started || !shm || !load_updates)return;
    if(load_in_movie){load_movie_seconds+=Sys_FloatTime()-load_movie_from;load_silent+=AW_MusicSilentSpans()-load_movie_silent;load_in_movie=0;}
    movie_note[0]=0;
    if(load_movie_seconds>0)
        sprintf(movie_note," (intro movie, %ld ms, not counted: the music is paused under it)",(long)(load_movie_seconds*1000));
    Con_Printf("Loading audio: %lu mixer updates, longest gap %ld ms (mixes %ld ms ahead), %lu late (%ld ms played again), music ran dry %lu times; longest gap from %s to %s%s\n",
        load_updates,(long)(load_longest*1000),(long)(shm->speed ? (shm->samples>>(shm->channels-1))*1000L/shm->speed : 0),
        load_late,(long)(shm->speed ? load_missed*1000L/shm->speed : 0),AW_MusicSilentSpans()-load_silent,
        load_gap_from,load_gap_to,movie_note);
    if(load_longest*1000<LOAD_TRACE_MS)return;
    for(i=0;i<load_gap_n;i++)
        Con_Printf("Loading audio trace: +%ld ms %c %s\n",(long)((load_gap_copy[i].at-load_gap_start)*1000),
            load_gap_copy[i].why,load_gap_copy[i].phase);
    Con_Printf("Loading audio trace: +%ld ms U %s (the update that ended the gap)\n",
        (long)((load_gap_end-load_gap_start)*1000),load_gap_to);
}

/* SOUND-BREAKS-UP-LOW-FPS-79: how many samples ahead this mix of play has to prepare so that the ring does not run dry
 * before the next one. A frame has several mixes (host.c, r_main.c, r_edge.c and S_Update), so the last mixes alone say
 * little: the longest gap of each of the last 29 to 32 frames counts. Frames and not seconds: a fast machine forgets a
 * long frame in a second or less, a slow one, where the next comes after five or ten, remembers it for more than ten.
 * Of these gaps the second longest decides, and a quarter more for frames that vary. The longest counts too, but for
 * twice the second at the most: in slow play one long frame (a file read) is the sign of more to come, in fast play it
 * changes nothing (twice the gap of 20 frames a second is the setting's default).
 * Never so much that the mixer could write over what is playing (an eighth of the ring stays free: the cursor is worked
 * out from the time, not read from the device). Up at once; down by a quarter of the time that was played, so what is
 * really left in the ring shrinks with it and the mixer never pauses. Below _snd_mixahead it changes nothing: about 12
 * frames a second with the default, if a frame had only one mix. */
static int S_MixLead(int samps)
{
	int		i, gap, longest, second;

	gap = mix_measured && soundtime > mix_last ? soundtime-mix_last : 0;
	mix_last = soundtime;
	mix_measured = true;
	if (gap > mix_gap)
		mix_gap = gap;
	longest = mix_gap;
	second = 0;
	for (i=0 ; i<MIX_FRAMES/4*2 ; i++)
	{
		if (mix_gaps[i] > longest)
		{
			second = longest;
			longest = mix_gaps[i];
		}
		else if (mix_gaps[i] > second)
			second = mix_gaps[i];
	}
	if (longest > second*2)
		longest = second*2;
	second += second>>2;
	if (second < longest)
		second = longest;
	if (second > samps-(samps>>3))
		second = samps-(samps>>3);
	mix_lead -= gap>>2;
	if (mix_lead < second)
		mix_lead = second;
	return mix_lead;
}

/* This mix comes MISSED samples after the ring ran dry. A sound started since the last mix was to begin where the painted
 * part ended, and that moment has passed: a short one was over before its first sample, a longer one lost its end
 * (SOUND-LOST-IN-LONG-FRAME-73: a menu click in one long frame). It begins with this mix instead: its deadline and its
 * voice's track (the mouth, the time left) move by the same amount. A sound that was already playing keeps its deadline,
 * and one that has ended or was stopped has no channel any more. */
static void S_LateStarts(int missed)
{
	extern void AW_SpeechShiftVoice(int,int,int);
	channel_t	*ch;
	int			i;

	if (!mix_started)
		return;
	for (i=0, ch=channels+NUM_AMBIENTS ; i<MAX_DYNAMIC_CHANNELS ; i++, ch++)
	{
		if (!(mix_started & (1U<<i)) || !ch->sfx)
			continue;
		ch->end += missed;
		if (ch->entnum >= 0)
			AW_SpeechShiftVoice (ch->entnum, ch->entchannel, missed);
	}
}

void S_Update_(void)
{
	unsigned        endtime;
	int				samps, lead, painted;
	qboolean		play;
    static int scene_primed;

	if (!sound_started || (snd_blocked > 0))
		return;

// Updates DMA time
	GetSoundtime();

    if(AW_MovieDebugPending())return;

    if(load_open){
        double now=Sys_FloatTime();
        int movie=AW_MovieActive()!=0;
        /* The intro movie plays inside the first load of a session (New Game): it pauses the music and the mixer
         * plays the movie's own sound, which AW_MovieUpdate feeds itself. Its time is no gap of the load's music
         * and the music standing paused is not "ran dry" (that was the first load's 219-259 ms "gap" and its dry
         * count in every measurement until v0.0.51-dev2); late updates still count, the movie's sound is sound. */
        if(movie!=load_in_movie){
            if(movie){load_movie_from=now;load_movie_silent=AW_MusicSilentSpans();}
            else{load_movie_seconds+=now-load_movie_from;load_silent+=AW_MusicSilentSpans()-load_movie_silent;}
            load_in_movie=movie;load_last_mix=now;load_trace(movie?'M':'E');
        }
        if(!movie && now-load_last_mix>load_longest){load_longest=now-load_last_mix;load_gap_from=load_mix_phase;load_gap_to=aw_load_phase;
            load_gap_start=load_last_mix;load_gap_end=now;load_keep_gap(load_last_mix);}
        load_last_mix=now;load_mix_phase=aw_load_phase;load_updates++;
        load_trace('U');
        /* the music's own disk reads go on through the load (no frame loop pumps them meanwhile) */
        if(!movie)AW_MusicLoadPump();
        if(paintedtime<soundtime){load_late++;load_missed+=soundtime-paintedtime;}
    }

	play = !aw_loading_music && !AW_MovieActive();	/* a load and a film keep their own lead */

// check to make sure that we haven't overshot
	if (paintedtime < soundtime)
	{
		AW_AudioLate(soundtime-paintedtime);
		mix_late++;
		mix_missed += soundtime-paintedtime;
		if (play)
			S_LateStarts (soundtime-paintedtime);
		paintedtime = soundtime;
	}

	samps = shm->samples >> (shm->channels-1);

// mix ahead of current position
	endtime = soundtime + _snd_mixahead.value * shm->speed;
    if(aw_loading_music && endtime<(unsigned)(soundtime+shm->speed))
        endtime=soundtime+shm->speed;
    if(play) {
        lead=S_MixLead(samps);
        if(endtime<(unsigned)(soundtime+lead))endtime=soundtime+lead;
    }
    else mix_measured=false;
    /* Prime the existing ring before the first expensive scene draw. Ordinary
     * controls retain the lead above after this startup prefill. */
    if(!scene_primed && cls.state==ca_connected && cl.worldmodel && cls.signon==SIGNONS) {
        unsigned prime=soundtime+(unsigned)(shm->speed*1.25f);
        if(endtime<prime)endtime=prime;
        scene_primed=1;
    }
	if (endtime - soundtime > samps)
		endtime = soundtime + samps;

#ifdef _WIN32
// if the buffer was lost or stopped, restore it and/or restart it
	{
		DWORD	dwStatus;

		if (pDSBuf)
		{
			if (pDSBuf->lpVtbl->GetStatus (pDSBuf, &dwStatus) != DD_OK)
				Con_Printf ("Couldn't get sound buffer status\n");

			if (dwStatus & DSBSTATUS_BUFFERLOST)
				pDSBuf->lpVtbl->Restore (pDSBuf);

			if (!(dwStatus & DSBSTATUS_PLAYING))
				pDSBuf->lpVtbl->Play(pDSBuf, 0, 0, DSBPLAY_LOOPING);
		}
	}
#endif

	S_PromptMix (play);
	painted = paintedtime;
	S_PaintChannels (endtime);
	if (paintedtime != painted)
		mix_started = 0;	/* what was started has begun; with nothing painted it still waits for its first sample */

	SNDDMA_Submit ();
}

/*
===============================================================================

console functions

===============================================================================
*/

void S_Play(void)
{
	static int hash=345;
	int	i;
	char name[256];
	sfx_t	*sfx;

	i = 1;
	while (i<Cmd_Argc())
	{
		if (!Q_strrchr(Cmd_Argv(i), '.'))
		{
			Q_strcpy(name, Cmd_Argv(i));
			Q_strcat(name, ".wav");
		}
		else
			Q_strcpy(name, Cmd_Argv(i));
		sfx = S_PrecacheSound(name);
		S_StartSound(hash++, 0, sfx, listener_origin, 1.0, 1.0);
		i++;
	}
}

void S_PlayVol(void)
{
	static int hash=543;
	int i;
	float vol;
	char name[256];
	sfx_t	*sfx;

	i = 1;
	while (i<Cmd_Argc())
	{
		if (!Q_strrchr(Cmd_Argv(i), '.'))
		{
			Q_strcpy(name, Cmd_Argv(i));
			Q_strcat(name, ".wav");
		}
		else
			Q_strcpy(name, Cmd_Argv(i));
		sfx = S_PrecacheSound(name);
		vol = Q_atof(Cmd_Argv(i+1));
		S_StartSound(hash++, 0, sfx, listener_origin, vol, 1.0);
		i+=2;
	}
}

void S_SoundList(void)
{
	int		i;
	sfx_t	*sfx;
	sfxcache_t	*sc;
	int		size, total;

	total = 0;
	for (sfx=known_sfx, i=0 ; i<num_sfx ; i++, sfx++)
	{
		sc = Cache_Check (&sfx->cache);
		if (!sc)
			continue;
		size = sc->length*sc->width*(sc->stereo+1);
		total += size;
		if (sc->loopstart >= 0)
			Con_Printf ("L");
		else
			Con_Printf (" ");
		Con_Printf("(%2db) %6i : %s\n",sc->width*8,  size, sfx->name);
	}
	Con_Printf ("Total resident: %i\n", total);
}


void S_LocalSound (char *sound)
{
	sfx_t	*sfx;

	if (nosound.value)
		return;
	if (!sound_started)
		return;

	sfx = S_PrecacheSound (sound);
	if (!sfx)
	{
		Con_Printf ("S_LocalSound: can't cache %s\n", sound);
		return;
	}
	S_StartSound (cl.viewentity, -1, sfx, vec3_origin, 1, 1);
}

/* S_LocalSoundBeside: a local sound that plays BESIDE the others (AUDIO-LOCAL-SOUND-CUTS-58). S_LocalSound's
 * entity channel -1 replaces every sound of the view entity, so the swish, the armour struck and Health Damage of
 * one blow cut each other and only the last was heard. Channel 0 never replaces: it takes a free dynamic channel,
 * else the one nearest its end (of the 8, MAX_DYNAMIC_CHANNELS). */
void S_LocalSoundBeside (char *sound)
{
	sfx_t	*sfx;

	if (nosound.value || !sound_started)
		return;
	sfx = S_PrecacheSound (sound);
	if (sfx)
		S_StartSound (cl.viewentity, 0, sfx, vec3_origin, 1, 1);
}


void S_ClearPrecache (void)
{
}


void S_BeginPrecaching (void)
{
}


void S_EndPrecaching (void)
{
}
