/* SPDX-License-Identifier: GPL-2.0-or-later
 * The regions' random sounds (aw_regionsnd.c, REGION-AMBIENT-SOUNDS-SILENT-70, v0.0.70): the rules there, the route in
 * aw_arealoop.h (the 2D one-shots). Needs quakedef.h (sfx_t). */
#ifndef AW_REGIONSND_H
#define AW_REGIONSND_H
/* Morrowind.ini [Weather] as the game ships it: Minimum Time Between Environmental Sounds=1.0, Maximum ...=5.0 (OpenMW's
 * fallbacks Weather_Minimum/Maximum_Time_Between_Environmental_Sounds; tools/mwscript/regionsound.py MIN_SECONDS and
 * MAX_SECONDS, kept equal by tests/test_region_sounds.py) */
#define AW_REGIONSND_MIN 1.0f
#define AW_REGIONSND_MAX 5.0f
/* the status line on dbg areasounds status (aw_arealoop_report); from AW_WeatherSoundInit */
void AW_RegionSoundInit(void);
/* once a frame from the mixer's frame (aw_weathersnd.c), before the area route's choice: DT in seconds */
void AW_RegionSoundFrame(float dt);
/* dbg areasounds status: the region, its sounds, the next roll, what was played */
void AW_RegionSoundPrint(void);
#endif
