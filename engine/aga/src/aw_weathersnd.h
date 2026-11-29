/* SPDX-License-Identifier: GPL-2.0-or-later
 * The weathers' sounds (aw_weathersnd.c, WEATHER-SOUNDS-MISSING-68, v0.0.70): the rules in aw_weather.h, the route in
 * aw_arealoop.h (the 2D sources). Needs quakedef.h (sfx_t). */
#ifndef AW_WEATHERSND_H
#define AW_WEATHERSND_H
/* the setting aw_weather_sounds and the frame call on the area sounds' route (aw_arealoop_before); from AW_WeatherInit */
void AW_WeatherSoundInit(void);
/* dbg weather's part: the setting, what plays and at what level, the strikes and the flash */
void AW_WeatherSoundPrint(void);
/* the thunder's flash brightness now, 0 none (OpenMW adds it to the fog, ambient and sun colours; AmiWind draws it as a
 * palette shift, aw_weather.h AW_WeatherFlashPercent, view.c aw_view_flash: THUNDER-FLASH-NOT-DRAWN-70) */
double AW_WeatherFlash(void);
/* aw_mwhost.c: the sample of the SNDS row SOUND and its record's volume through OpenMW's curve; NULL without one */
sfx_t *AW_MwscriptSoundSfx(int sound,float *level);
#endif
