/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg soundlog (DBG-SOUND-PLAY-LOG-74): one console line for every sound the game starts while it is on, so that a
 * test can wait for a sound by its line (waitfor line "Sound log: fx/item/drink") and a log says which sounds played,
 * from where and how loud, without an ear on a clip. Off by default and not saved.
 *
 *   dbg soundlog on [TEXT]   every sound from now on (TEXT: only those whose file name holds it, either case)
 *   dbg soundlog off         nothing more
 *   dbg soundlog [status]    on or off, the filter, the sounds logged and left out, the last line
 *
 * What it logs: every start of the sound system (snd_dma.c S_StartSound: the scripts' and the engine's sounds, the
 * sound events, the interface's local sounds, the voices) and every fixed loop a map places (S_StaticSound), whether
 * or not the mixer then finds it audible; one line each, before anything is mixed:
 *   Sound log: NAME, SOURCE, at X Y Z, D from the listener (within its reach R: heard), volume V%, attenuation A
 * NAME the sound's file as the sound system names it; SOURCE local (the interface or the player's own, no place: the
 * listener's own channel, at full volume), the player (entity N), the world (entity 0), entity N (ITS NAME) or a fixed
 * loop (a map's ambient sound); the place in the engine's units of the map in play, rounded; the reach is the
 * distance at which the original's falloff reaches silence (1000 divided by the attenuation; 0: everywhere, "heard
 * everywhere"). The area sounds' loops are mixed apart (dbg areasounds status names them) and the music is streamed
 * (docs/AUDIO.md); neither is a start of the sound system.
 * Cost: off, one pointer test at each sound's start (no frame cost); on, one console line per sound (and its compare
 * with the filter), nothing allocated, about 200 bytes of static state. */
#ifndef AW_SOUNDLOG_H
#define AW_SOUNDLOG_H

/* who started it */
enum {AW_SL_LOCAL,AW_SL_PLAYER,AW_SL_WORLD,AW_SL_ENTITY,AW_SL_FIXED,AW_SL_SOURCES};
/* what the words ask for */
enum {AW_SL_STATUS,AW_SL_ON,AW_SL_OFF};
#define AW_SL_FILTER 32          /* a filter's characters, its end included */
#define AW_SL_CLIP 1000.0f       /* snd_dma.c sound_nominal_clip_dist: the falloff's reach at attenuation 1 */

typedef struct {
    const char *name;            /* the sound's file, as the sound system names it */
    int source;                  /* AW_SL_* */
    int entnum;                  /* the entity that started it (AW_SL_PLAYER, AW_SL_ENTITY) */
    const char *who;             /* that entity's name ("" or NULL: none) */
    float origin[3];             /* where it plays, the engine's units of the map in play */
    float distance;              /* from the listener */
    float volume;                /* 0 to 1 */
    float attenuation;           /* 0 heard everywhere, 1 normal, 2 idle, 3 static: the reach AW_SL_CLIP / it */
} aw_sl_sound_t;

/* The words after dbg soundlog (ARGC of them in ARGV) into VERB (AW_SL_*) and FILTER (SIZE bytes; "" none): none or
 * status: the status; on [TEXT]; off. 1 when they parse; 0 not (another word, a word after off or status, a filter of
 * AW_SL_FILTER characters or more, more than two words). */
int AW_SoundLogArgs(int argc,char **argv,int *verb,char *filter,int size);
/* 1 when the file NAME holds FILTER (letters in either case; "" or NULL: every sound); 0 not or no NAME */
int AW_SoundLogWanted(const char *name,const char *filter);
/* who started it: FIXED 1 a map's fixed loop; ENTNUM the entity, VIEW the player's view entity; ZERO 1 when it plays
 * at 0 0 0 (a local sound is started at the listener's own place, the origin unused) */
int AW_SoundLogSource(int entnum,int view,int fixed,int zero);
/* the line for S into OUT (SIZE bytes, cut short and ended if it is too small): its length, 0 when nothing fits */
int AW_SoundLogLine(const aw_sl_sound_t *s,char *out,int size);
/* the engine side (aw_soundlog.c): the command, its hook NULL (off) */
void AW_SoundLogInit(void);

#endif
