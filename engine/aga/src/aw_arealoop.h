/* SPDX-License-Identifier: GPL-2.0-or-later
 * The area sounds (SOUND-MARKERS-58, v0.0.70): every looping sound of the world on one route of its own beside the
 * mixer's eight entity channels. Its sources: the loops the scripts start (PlayLoopSound3D and PlayLoopSound3DVP: the
 * original's sound markers in caves, tombs, docks and ruins, and the scripted objects' own: lava, waterfalls, steam, the
 * Ghostfence) and the placed lights' own sounds (a light record's sound: the torches' and fires' crackle, the Dwemer
 * lamps' hum).
 *
 * Rules from OpenMW 0.53, written independently:
 *   - the record's volume byte V is heard at 10^((V/255*3348-3348)/2000) (mwsound/soundbuffer.cpp insertSound);
 *   - the hearing distances are the record's min and max times fAudioMinDistanceMult and fAudioMaxDistanceMult, the
 *     defaults when both are 0 (the same file; the builder writes them: tools/mwscript/hearing.py);
 *   - the falloff is OpenAL's inverse distance, clamped (mwsound/openaloutput.cpp: AL_INVERSE_DISTANCE_CLAMPED with
 *     the reference distance at min and the rolloff 1): full volume up to min, min/d beyond it, and past max the sound
 *     fades out (soundmanagerimp.cpp cull3DSound) until it comes back in range;
 *   - a placed light that is not off by default plays its sound looped at its place (mwclass/light.cpp insertObject).
 *
 * AmiWind's mixing (the budget): of the sources heard at the player, at most AW_AREALOOP_MIX different sounds are mixed
 * at once, the loudest at the player first (the nearest, for one sound); the sources of one sound are summed onto one
 * channel (as Quake mixes its static sounds: five torches cost one), so a room's twenty torches and five drips cost two
 * channels. Far and silent sources are not mixed and their samples are not read while they are silent. A voice, a
 * footstep, a door or a spell never loses its channel to an area loop: the area loops never take one of the eight. A
 * sound coming in or going out fades over a quarter of a second, never a click.
 *
 * Memory: the samples of the loaded map's sources are read once when the map's sources are attached (the map change)
 * and kept in Quake's sound cache; at the next map change the previous map's samples that the new map does not use
 * are freed at once (memory rule: unload the previous set on every swap). Resident: the source table and the mix
 * channels, AW_AREALOOP_SOURCES * 40 + AW_AREALOOP_MIX * 64 bytes.
 *
 * Setting: aw_area_sounds (default 1, saved; dbg areasounds on|off, dbg areasounds for the counts). Off: every area
 * loop fades out; the sources stay known, so on brings them back where they are.
 *
 * The 2D sources (v0.0.70, WEATHER-SOUNDS-MISSING-68): sounds with no place of their own, heard alike everywhere and
 * centred, on the same budget as the placed ones (of everything heard, the AW_AREALOOP_MIX loudest different sounds are
 * mixed): the weather's loops (its ambient loop and its rain loop: OpenMW 0.53 mwworld/weather.cpp WeatherManager::update
 * plays them with playSound, PlayMode::Loop, no place) and its thunder (Weather::lightningAndThunder: playSound once, no
 * place; aw_weathersnd.c). They are not a map's sources: a map change keeps them (AW_AreaLoopReset), S_StopAllSounds
 * silences their channels and the loops come back within a quarter of a second. A one-shot starts at its full level
 * (no fade in), plays its sample once and ends; one that finds the six channels taken by louder sounds is not played.
 * Their samples are held (AW_AreaLoopHold: the name kept, the sample read then) and released (AW_AreaLoopRelease: freed
 * once no channel plays it), so a weather's samples are in memory only while it is heard: unload the previous set on
 * every swap. Resident: AW_AREALOOP_FLAT * 8 + AW_AREALOOP_ONCE * 12 + AW_AREALOOP_HELD * 12 bytes, 4 more a mix channel
 * and the choice's scratch 6 rows more (20 bytes a row): 304 bytes in all as written for v0.0.70. Each 2D loop costs 28
 * bytes (its 8 and its row of 20 in the choice's scratch, AW_AreaLoopUpdate's heard[]): the third and fourth, v0.0.73,
 * 56 bytes more.
 *
 * The one-shots at a place and the timed one-shots (v0.0.70, ACTIVATOR-OWN-SOUND-SILENT-70): a one-shot may have a place
 * (AW_AreaLoopOnceAt): then it is heard as a placed source is (OpenMW's falloff from its place, Quake's stereo), its
 * level following the listener while it plays, and one not heard where it starts is not played. A timed one-shot is a
 * map's source that plays a one-shot at its place every PERIOD seconds, first OFFSET seconds after the map's sources
 * were attached (AW_AreaLoopPulse): an animated object's sound keys, which OpenMW fires each time its looping idle
 * group passes them (mwmechanics/character.cpp handleTextKey: 'sound: ID', playSound3D at the object). Their clocks
 * run with the game (aw_arealoop_paused: a paused game holds them, as it holds OpenMW's animations), they go with the
 * map (AW_AreaLoopReset) and their samples are read with the map's (AW_AreaLoopSettle); a taken or disabled object is
 * silent (aw_arealoop_gone). A one-shot returns a token, nonzero, that AW_AreaLoopOncePlaying asks about (the regions'
 * random sounds play one at a time: aw_regionsnd.c, REGION-AMBIENT-SOUNDS-SILENT-70). Resident: AW_AREALOOP_PULSES * 48
 * bytes, the one-shots 24 bytes more each. */
#ifndef AW_AREALOOP_H
#define AW_AREALOOP_H

#define AW_AREALOOP_SOURCES 192   /* a map's sources: the scripts' loops (aw_mwhost.c LOOPS) and its lights */
#define AW_AREALOOP_MIX 6         /* different sounds mixed at once; the busiest room has 12 different sounds */
#define AW_AREALOOP_FADE 4.0f     /* full scale per second: a quarter of a second in or out */
/* 2D loops: the weather's ambient loop (0) and its rain loop (1, aw_weathersnd.c), the camera's underwater loop (2,
 * aw_breath.c, UNDERWATER-SOUND-SILENT-70), the near-water loop (3, aw_breath.c, NEAR-WATER-SOUND-SILENT-70) */
#define AW_AREALOOP_FLAT 4
/* one-shots playing at once: the thunder (two while one plays out), the region's sound, the objects' keys (a Clockwork
 * City spike trap: four in 2.5 s); at most 15 (a token keeps the slot in 4 bits) */
#define AW_AREALOOP_ONCE 8
/* samples held for the 2D sources (the weather's loops, the next thunder, the next region sound) */
#define AW_AREALOOP_HELD 8
#define AW_AREALOOP_PULSES 32     /* a map's timed one-shots: the busiest room has 8 keys (two spike traps) */

/* the source keys: a script loop by its slot, a light by its row of the map's light sounds, an object's sound key by
 * its row of the map's object sounds */
#define AW_AREALOOP_SCRIPT(slot) (0x01000000u|(unsigned)(slot))
#define AW_AREALOOP_LIGHT(row) (0x02000000u|(unsigned)(row))
#define AW_AREALOOP_OBJECT(row) (0x03000000u|(unsigned)(row))
#define AW_AREALOOP_KIND(key) ((key)>>24)

/* OpenMW's volume curve of a sound record's volume byte (0..255) */
float AW_AreaLoopRecordVolume(int volume_byte);
/* OpenMW's falloff: the gain at distance D (engine units) of a sound heard fully to NEAR and up to FAR */
float AW_AreaLoopFalloff(float d,float near_units,float far_units);

/* A new map: every source goes, the mix channels fall silent; the samples of these sources are remembered, so
 * AW_AreaLoopSettle can free the ones the new map does not use. */
void AW_AreaLoopReset(void);
/* Start or update the source KEY: SFX at ORIGIN (engine units), LEVEL (0..1, the curve already applied), heard fully
 * to NEAR and up to FAR (engine units); REFERENCE: its placement (0 none), silent while that placement is disabled or
 * taken. Returns 0 when the table is full (counted, the console says it once a map). */
int AW_AreaLoopStart(unsigned key,sfx_t *sfx,const vec3_t origin,float level,float near_units,float far_units,
                     unsigned reference);
void AW_AreaLoopStop(unsigned key);
int AW_AreaLoopPlaying(unsigned key);
void AW_AreaLoopMove(unsigned key,const vec3_t origin);
/* After a map's sources are attached: free the previous map's samples it does not use, read the new ones' */
void AW_AreaLoopSettle(void);
/* Once a frame from S_Update: the gains at the listener, the choice of what is mixed, the fades. DT in seconds. */
void AW_AreaLoopUpdate(const vec3_t listener,const vec3_t right,float dt);
/* The mixer (snd_mix.c): paints the chosen channels into the paint buffer from START to END (paint samples) */
void AW_AreaLoopPaint(int start,int end);
/* S_StopAllSounds: the mix channels fall silent at once (the sources stay) */
void AW_AreaLoopSilence(void);
/* a channel of the area loops plays SFX, a source names it or it is held (S_SfxFree: its name slot is not handed on) */
int AW_AreaLoopUses(const sfx_t *sfx);
void AW_AreaLoopInit(void);

/* The 2D sources (above). The 2D loop SLOT (0..AW_AREALOOP_FLAT-1) plays SFX at LEVEL (0..1, the record's curve
 * applied); NULL or a level of 0: it falls silent (fades out). */
void AW_AreaLoopFlat(int slot,sfx_t *sfx,float level);
/* SFX once at LEVEL from its start; 0 when every one-shot slot plays (counted) or it is not heard, else its token */
int AW_AreaLoopOnce(sfx_t *sfx,float level);
/* SFX once at ORIGIN (engine units), LEVEL (the record's curve applied), heard fully to NEAR and up to FAR: a placed
 * one-shot (above); 0 as AW_AreaLoopOnce, else its token */
int AW_AreaLoopOnceAt(sfx_t *sfx,const vec3_t origin,float level,float near_units,float far_units);
/* 1 while the one-shot TOKEN waits for its channel or plays; 0 once it has ended or was not played */
int AW_AreaLoopOncePlaying(int token);
/* A timed one-shot of the map (above), keyed KEY: SFX at ORIGIN, LEVEL, NEAR, FAR as AW_AreaLoopOnceAt, every PERIOD
 * seconds (at least 0.05), first OFFSET seconds from now; silent while REFERENCE (0 none) is taken or disabled.
 * 0 when the table is full (counted) or the period is too short. */
int AW_AreaLoopPulse(unsigned key,sfx_t *sfx,const vec3_t origin,float level,float near_units,float far_units,
                     unsigned reference,float period,float offset);
/* 1 while the game is paused (a menu, the console, a modal window): the timed one-shots' clocks stand still;
 * aw_weathersnd.c sets it; NULL: never paused */
extern int (*aw_arealoop_paused)(void);
/* dbg areasounds status: the line of the regions' random sounds (aw_regionsnd.c sets it); NULL none */
extern void (*aw_arealoop_report)(void);
/* hold SFX for a 2D source: its name kept and its sample read now; 0 when the table is full */
int AW_AreaLoopHold(sfx_t *sfx);
/* SFX no longer held: its sample is freed once no channel or source plays it (at once when none does) */
void AW_AreaLoopRelease(sfx_t *sfx);
/* once a frame before the choice (frame_update; aw_weathersnd.c sets it): DT in seconds; NULL none */
extern void (*aw_arealoop_before)(float dt);
/* 1 while the area sounds are on (aw_area_sounds): off, a 2D source's owner releases its samples */
int AW_AreaLoopOn(void);

/* 1 when the placement REFERENCE was disabled or taken (aw_mwhost.c sets it: AW_ObjectDisabled); NULL: never */
extern int (*aw_arealoop_gone)(unsigned int reference);

typedef struct {
    unsigned long started,stopped,refused,loads,load_bytes,freed,freed_bytes,preloaded,mixes_painted,peak_sources;
    int sources,heard,mixed,lights,scripts;
    /* the 2D sources: loops sounding now, one-shots playing, samples held (and their bytes); one-shots played, not
     * played (louder sounds had the channels), refused (every slot playing) */
    int flat,once,held;unsigned long held_bytes,once_played,once_dropped,once_refused;
    /* the timed one-shots on this map; session: keys played (a one-shot queued), keys silent (the object gone, the
     * area sounds off, or no one-shot slot free) */
    int pulses;unsigned long pulses_fired,pulses_silent;
} aw_arealoop_stats_t;
const aw_arealoop_stats_t *AW_AreaLoopStats(void);
#endif
