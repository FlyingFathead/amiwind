/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_SKY_H
#define AW_SKY_H
/* Reserved semantic depth for sky-filled background spans only. */
#define AW_SKY_BACKGROUND_DEPTH (-32768)
#define AW_SHARED_SKY_PATH "gfx/aw_shared_sky.lmp"
#define AW_SHARED_SKY_BYTES (256*128)
#define AW_NIGHT_SKY_PATH "gfx/aw_night_sky.lmp"
#define AW_NIGHT_SKY_ART_BYTES (128*128+2*8*24*24)
#define AW_NIGHT_SKY_STAR_MASK_BYTES (128*128/8)
#define AW_NIGHT_SKY_PAYLOAD (AW_NIGHT_SKY_ART_BYTES+AW_NIGHT_SKY_STAR_MASK_BYTES)
#define AW_NIGHT_SKY_BYTES (16+AW_NIGHT_SKY_PAYLOAD)
void R_InitDayNight(void);
int R_SkyExterior(void);
/* Current exterior fog ramp; NULL preserves the legacy presentation. */
const unsigned char *R_DayNightFogColours(void);
/* Interior fog ramp toward R G B (INTERIOR-FOG-UNUSED-51): 16 x 256 bytes, NULL before the palette grid. */
const unsigned char *R_InteriorFogColours(int r,int g,int b);
/* The weather's land fog span against Clear's this frame, in 1/256 (256: the exterior fog of before; aw_weather.h
 * AW_WeatherFogScale, SOL-WEATHER-SKY-SNOW-68). */
int R_SkyWeatherFogScale(void);
/* Light-space night: lightstyles from AW_LAMP_STYLE up are lamps and are never
 * dimmed by r_daylight (8.8 fixed point, 256 = full daylight; r_light.c). */
#define AW_LAMP_STYLE 32
/* Baked faces lit mainly by a warm (orange) lamp carry this style (the
 * converter's interior_lighting.WARM_STYLE): shown like style 0, built with
 * the warm colour table (r_surf.c R_SurfaceWarm). */
#define AW_WARM_STYLE 31
extern int r_daylight;
/* NIGHT-EYE-DETECT-NO-EFFECT-71 (aw_effects.h AW_EffectsNightEyeLight): the light the player's Night Eye adds to every
 * lit surface and model (renderer light units, 0: none; r_light.c). The game frame sets aw_night_eye_light (aw_cast.c);
 * the frame's setup takes it into r_night_eye, and a change rebuilds the surface cache once (r_misc.c). */
extern int r_night_eye,aw_night_eye_light;
/* 0 switches lamp styles off (light gallery A/B); 1 by default. */
extern int r_lamps;
/* dbg campfires (aw_campfires, aw_guard_torch.c): 0 hides the exterior fire light (the placed models' light
 * levels, r_surf.c, and the fire rows of the night lamps, aw_lamps.c) and the exterior static flames; 1 by default. */
extern int r_campfires;
/* Night window glow (aw_lamps.c fills, r_surf.c reads): the loaded map's
 * window-glass textures, lit like emissive glass while r_night_windows_on. */
#define R_NIGHT_WINDOWS 32
/* Warm light table built by r_sky.c from aw_light_hue (NULL until built):
 * used per surface for dynamic light and night glow (aw_warm_light, r_surf.c). */
extern unsigned char *r_warm_colormap;
/* Light tint tables (world format 0.13, a placement's aw_tint 1-7): 1 is the
 * warm table, 2-7 fixed hues (r_sky.c). Built on first use: r_surf.c marks a
 * tint it wanted in r_tint_wanted (bit = tint), r_sky.c builds it next frame
 * and flushes the surface cache; NULL until then (the plain table is used). */
#define AW_TINTS 8
extern unsigned char *r_tint_colormap[AW_TINTS];
extern int r_tint_wanted;
/* Dynamic-light slots holding a cool (bluish) lamp this frame (aw_lamps.c):
 * surfaces they light keep the plain table. */
extern unsigned char r_dlight_cool[32];
extern struct texture_s *r_night_windows[R_NIGHT_WINDOWS];
extern int r_night_window_count,r_night_windows_on;
int R_StyleLight(int style);
/* Unlit sprites/particles: palette shade for the current daylight, NULL by day. */
extern const unsigned char *d_nightshade;
/* Background-only presentation after depth occlusion. Unnormalised world ray. */
unsigned char R_DayNightSkyPixel(unsigned char colour,float x,float y,float z,int fog);
const float *R_DayNightSunDirection(void);
/* Pure saved-date orbit, independent of renderer caches/assets/settings.
 * Masser=0, Secunda=1. Returns above-horizon; phase is optional (0..7). */
int R_NightMoonOrbit(int moon,int milliseconds,int days,float direction[3],int *phase);
/* Masser=0, Secunda=1; NULL when hidden or no valid owned atlas. */
const float *R_DayNightMoonDirection(int moon);
/* 1 while a script's TurnMoonRed holds Secunda in the script colour (aw_story.c, saved; MWSCRIPT-GAPS-63). */
int AW_MoonRed(void);
/* Procedural legacy colors follow the versioned private asset palette remap. */
unsigned char R_SkyLegacyColour(unsigned char index);
/* Validated shared cloud roles use a broader texture projection. */
extern float r_sky_texture_scale;
#endif
