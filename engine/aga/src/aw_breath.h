/* SPDX-License-Identifier: GPL-2.0-or-later
 * Breath and drowning under water (UNDERWATER-BREATH-62; docs/PLAYER_MOVEMENT.md "Breath and drowning").
 *
 * Rules from the original game as OpenMW 0.51 implements them (apps/openmw/mwmechanics/actors.cpp updateDrowning,
 * mwgui/hud.cpp setDrowningTimeLeft), written independently:
 * - while the player's head is under water (Quake: the eyes in a water volume, waterlevel 3) and no Water Breathing
 *   is on him, the breath left falls by the time passed, down to 0; out of the water (or with Water Breathing) it is
 *   full again at once: fHoldBreathTime seconds (Morrowind.esm: 20);
 * - with no breath left he loses fSuffocationDamage (3) health a second, continuously, and the "drown" sound plays
 *   (again whenever it has ended); god mode takes none (the one world-damage check, aw_combat.c AW_CombatHurtPlayer);
 * - Water Breathing is any magnitude of the effect (number 0) on the player: a race's ability (the Argonians'), a
 *   potion, a spell, a worn Constant Effect item, a script's ModWaterBreathing;
 * - the breath bar is shown while the breath left is under the full time (so: under water without Water
 *   Breathing), and it flashes once the breath is gone.
 * The settings come from the player's own master file at build time (combat/settings.txt "breath" lines,
 * tools/prepare_combat.py BREATH_SETTINGS); an image without them uses the original's values.
 * Not kept in saved games: a load, a new map or New Game gives a full breath. In noclip the breath stays full.
 *
 * The rules are pure functions (aw_breath_rules.c; tests/aga_breath_rules_test.c); aw_breath.c applies them. */
#ifndef AW_BREATH_H
#define AW_BREATH_H

#define AW_BREATH_HOLD_DEFAULT 20.0f         /* fHoldBreathTime, Morrowind.esm */
#define AW_BREATH_SUFFOCATION_DEFAULT 3.0f   /* fSuffocationDamage, Morrowind.esm */
#define AW_BREATH_WATER (-3)                 /* CONTENTS_WATER, bspfile.h */
#define AW_BREATH_SLIME (-4)                 /* CONTENTS_SLIME: water to breathe in, too */

typedef struct {float hold,suffocation;} aw_breath_settings_t;
#define AW_BREATH_SETTING_COUNT 2
void AW_BreathSettingsDefault(aw_breath_settings_t *s);
/* one "breath NAME VALUE" setting (fHoldBreathTime, fSuffocationDamage; case ignored); 1 when NAME is one of them
 * and VALUE is a number >= 0 */
int AW_BreathSettingSet(aw_breath_settings_t *s,const char *name,float value);
/* 1 when the head is under water: the eyes in a water (or slime) volume; lava is not water to hold the breath in */
int AW_BreathSubmerged(int watertype,int waterlevel);
/* UNDERWATER-SOUND-SILENT-70: 1 when the listener (the camera) is under water. OpenMW 0.53 plays the "Underwater" sound
 * record looped, outside the sound environment, while the camera is under water (mwworld/worldimp.cpp: isUnderwater on
 * the camera's position: below its cell's water level) and ends it when the camera leaves the water
 * (mwsound/soundmanagerimp.cpp). Here: the camera point in a water or slime volume (CONTENTS), or outdoors (INTERIOR 0)
 * below the sea level, Z < 0 (the exterior water height; a CHIM world's sea is a drawn surface over a thin water
 * volume, aw_ambient.c AW_AmbientInWater). Lava is not water. */
int AW_BreathListenerUnder(int contents,int interior,float z);
/* NEAR-WATER-SOUND-SILENT-70 (v0.0.73): the near-water sound's volume (0..1, before the record's own volume), as OpenMW
 * 0.53 mwsound/watersoundupdater.cpp getVolume gives it: 1 while the listener is UNDER water; else 0 in a cell without
 * water (HAS_WATER 0); outdoors (INTERIOR 0) with the player's feet FEET_Z within OUTDOOR_TOL of the water level
 * WATER_Z, the share of the POINTS x POINTS terrain points around him that lie under water, SEA_POINTS of them, twice
 * over (min 1; with POINTS 1 or less the depth's own ramp instead); indoors within INDOOR_TOL, (INDOOR_TOL - distance)
 * / INDOOR_TOL; else 0. Heights and tolerances in one unit, whichever. */
float AW_BreathNearWaterVolume(int under,int interior,int has_water,float water_z,float feet_z,int sea_points,int points,
                               float indoor_tol,float outdoor_tol);
/* The offset of terrain point I (0..POINTS-1) along one axis from the player: -RADIUS + I x (2 RADIUS / (POINTS-1)),
 * OpenMW's grid (0 with POINTS 1 or less) */
float AW_BreathNearWaterOffset(int i,int points,float radius);
/* the breath left after DT seconds: falling while SUBMERGED and not BREATHING (Water Breathing), never below 0;
 * else HOLD (full at once). LEFT < 0 means "full" (not yet set). */
float AW_BreathStep(float left,float hold,int submerged,int breathing,float dt);
/* the health lost over DT seconds with LEFT breath: SUFFOCATION x DT once it is 0, else 0 (never negative) */
float AW_BreathDamage(float left,float suffocation,float dt);
/* the bar: shown while LEFT is under HOLD; its fill 0..1 */
int AW_BreathBarShown(float left,float hold);
float AW_BreathFraction(float left,float hold);
/* SAVE-STATE-PARITY-73: the breath left, kept in the saved game as the named fact AW_BREATH_FACT (OpenMW 0.53
 * components/esm3/npcstats.cpp save 214-215, DRTI mTimeToStartDrowning: the seconds before drowning starts), in
 * tenths of a second plus 1; 0 (no fact) a full breath. Before, a load gave a full breath whatever the save held. */
#define AW_BREATH_FACT "amiwind:breath"
/* LEFT (AW_BreathStep's: < 0 or HOLD and above full) as the fact's value */
long AW_BreathFactValue(float left,float hold);
/* the fact's VALUE back as a breath left: -1 full (0, or a damaged value below it); else 0 .. HOLD */
float AW_BreathFromFact(long value,float hold);

/* Engine glue (aw_breath.c). */
void AW_BreathInit(void);
void AW_BreathPhysics(void);
/* the hold and suffocation settings as the image gives them (the NPCs' drowning, aw_drown.c, uses the same) */
void AW_BreathSettingsGet(aw_breath_settings_t *out);
/* the "drown" sound as the image gives it (combat/settings.txt "breath sound <path> <seconds>"): its path, or NULL when
 * the image has none, and its length in *SECONDS; the NPCs' drowning plays the same sample (ACTOR-DROWN-SOUND-68) */
const char *AW_BreathSound(float *seconds);
/* aw_ui.c: the breath bar (top of the view, the middle) when shown: its fill and whether it flashes; 0 none */
extern int (*aw_breath_bar)(float *fraction,int *flashing);

#endif
