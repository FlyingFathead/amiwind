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
// view.c -- player eye positioning

#include "quakedef.h"
#include "r_local.h"
#include "aw_hand_models.h"
#include "aw_vanish.h"
#include "aw_look.h"   /* the player's look range: the drawn view's too (PLAYER-LOOK-RANGE-ORIGINAL-76) */

/* aw_view.c (docs/THIRD_PERSON.md): the player's view mode, once per frame before the view is
 * set up, and its camera in place of Chase_Update while it owns the chase camera. NULL in
 * fixtures without it. */
void (*aw_view_frame)(void);
int (*aw_view_camera)(void);

/*

The view is allowed to move slightly from it's true position for bobbing,
but if it exceeds 8 pixels linear distance (spherical, not box), the list of
entities sent from the server may not include everything in the pvs, especially
when crossing a water boudnary.

*/

cvar_t		lcd_x = {"lcd_x","0"};
cvar_t		lcd_yaw = {"lcd_yaw","0"};

cvar_t	scr_ofsx = {"scr_ofsx","0", false};
cvar_t	scr_ofsy = {"scr_ofsy","0", false};
cvar_t	scr_ofsz = {"scr_ofsz","0", false};

cvar_t	cl_rollspeed = {"cl_rollspeed", "200"};
cvar_t	cl_rollangle = {"cl_rollangle", "2.0"};

cvar_t	cl_bob = {"cl_bob","0.02", false};
cvar_t	cl_bobcycle = {"cl_bobcycle","0.6", false};
cvar_t	cl_bobup = {"cl_bobup","0.5", false};

/* Torch V1 keeps Quake forward depth bob;0 avoids revealing clipped arm ends. */
/* Saved inspection preference; only explicit 1 restores noclip stride bob. */
cvar_t aw_noclipwobble = {"aw_noclipwobble","0", true};
cvar_t aw_torch_depth_bob = {"aw_torch_depth_bob","0", true};
/* FP-WEAPON-SWAY-61 (the maintainer's decisions, 5 November and 31 December 2026): the first-person hands and weapon.
 * 1 "AmiWind groove" (the default up to v0.0.78-dev5): the held weapon sways forward and back with the walking bob (Quake's view model
 * depth bob) and the ready hands play their idle clip; 2 "Morrowind stiff" (the default): the hands stay still on the screen (no
 * stride sway, the idle clip held on its first frame) and only drawing, putting away and the attack move them. The
 * eye's own bob (cl_bob) is not part of it. Saved; Options > Controls > Weapon sway, dbg camera sway 1|2. */
cvar_t aw_fp_sway = {"aw_fp_sway","2", true};
/* FP-FOREARMS-BELOW-VIEW-61: the first-person model's own view, as the original and OpenMW 0.51 draw it. OpenMW draws
 * the first-person arms, the weapon and the held light with their own vertical field of view (npcanimation.cpp
 * OverrideFieldOfViewCallback; settings "first person field of view", 60), and its first-person neck turns them by
 * 0.75 of the view's pitch (npcanimation.cpp runAnimation, mFirstPersonNeckController: the rotate factor 0.75, 1 only
 * while aiming accurately), the camera riding the head on that neck (base_anim.1st.nif: Camera under Bip01 Head under
 * Bip01 Neck), so seen from the eye the arms turn by a quarter of the pitch the other way: looking down they rise into
 * the view with the forearms and sleeves, looking up they sink. Our view is 2.1 times as wide as high at fov 90 (a
 * vertical field of about 51 degrees), so drawn with the world's projection the arms were larger and only the hands
 * reached into the bottom edge.
 * aw_fp_view 1 (the default, saved): the original's first-person view, the field V_FP_FOV and the neck's V_FP_NECK;
 * 0: the previous method, the world's projection and the arms following the view's whole pitch. dbg camera fpview. */
cvar_t aw_fp_view = {"aw_fp_view","1", true};
/* The factor the world's projection scale is multiplied by for the first-person model: TAN_HALF the tangent of half
 * its vertical field of view, HALF the view's half height in pixels, YSCALE the world's vertical scale (pixels per
 * unit of y/z, r_main.c); the model's half height is then TAN_HALF in y/z. 1 (the world's) for a bad input. */
float V_FirstPersonScale (float tan_half, float half, float yscale)
{
    float k;
    if (!(tan_half > .01f && tan_half < 100) || !(half > 0 && half < 100000) || !(yscale > 0 && yscale < 1e7f))
        return 1;
    k = half / tan_half / yscale;
    return k > .05f && k < 20 ? k : 1;
}
/* The first-person model's pitch for the view's PITCH: FACTOR of it (0..1; a bad factor is OpenMW's 0.75). */
float V_FirstPersonPitch (float pitch, float factor)
{
    if (!(factor >= 0 && factor <= 1))
        factor = V_FP_NECK;
    if (!(pitch > -1000 && pitch < 1000))
        return pitch;
    return pitch * factor;
}

cvar_t	v_kicktime = {"v_kicktime", "0.5", false};
cvar_t	v_kickroll = {"v_kickroll", "0.6", false};
cvar_t	v_kickpitch = {"v_kickpitch", "0.6", false};

cvar_t	v_iyaw_cycle = {"v_iyaw_cycle", "2", false};
cvar_t	v_iroll_cycle = {"v_iroll_cycle", "0.5", false};
cvar_t	v_ipitch_cycle = {"v_ipitch_cycle", "1", false};
cvar_t	v_iyaw_level = {"v_iyaw_level", "0.3", false};
cvar_t	v_iroll_level = {"v_iroll_level", "0.1", false};
cvar_t	v_ipitch_level = {"v_ipitch_level", "0.3", false};

cvar_t	v_idlescale = {"v_idlescale", "0", false};

cvar_t	crosshair = {"crosshair", "0", true};
int (*aw_companion_crosshair)(int x, int y);	/* aw_companion.c */
int (*aw_inspect_crosshair)(void);
/* aw_view.c: the vanity orbit, the Toggle POV orbit or dbg cam orbit turns the camera (no crosshair). */
int (*aw_view_orbiting)(void);
/* UI-HUD-TOGGLE-KEY-51: Ctrl+Alt+H (dbg photomode hud) hides the HUD and the crosshair (aw_photo.c
 * toggles it, screen.c draws the full view without the HUD); not saved. */
int aw_hud_hidden;
cvar_t	cl_crossx = {"cl_crossx", "0", false};
cvar_t	cl_crossy = {"cl_crossy", "0", false};

/* The player's crosshair (aw_photo.c: aw_crosshair_colour / aw_crosshair_shape).
 * Classic + Cross is Quake's '+' character exactly as before v0.0.48 (centre at
 * x+3, y+3 of its 8x8 cell); the rest are a few Draw_Fill spans in one palette
 * entry, found once per colour/palette change (no per-frame search).
 * v_palette_serial (PALETTE-PER-AREA-72): aw_palset.c counts it up when a palette set writes another shown palette
 * into host_basepal (the pointer stays), so these picks and the shown palette follow. */
int v_palette_serial;
static int V_CrosshairColour (int value)
{
    static int cached_value = -1, cached_index, cached_serial;
    static byte *cached_palette;
    const unsigned char *rgb;
    int i, first, last, bank, d, best, r, g, b;

    if (value <= 0 || !host_basepal)
        return 254;
    if (value == cached_value && host_basepal == cached_palette && v_palette_serial == cached_serial)
        return cached_index;
    rgb = AW_CrosshairColourRGB (value);
    /* Yellow, green and blue: the reserved status-bar bank 225..253 when the
     * palette has it (ui_palette.py), else the whole palette. */
    bank = 0;
    for (i = 225; i < 254 && value >= 2; i++)
        if (memcmp (host_basepal + i*3, host_basepal + 224*3, 3))
            bank = 1;
    first = bank ? 225 : 0;
    last = bank ? 253 : 254;
    best = 2147483647;
    cached_index = 254;
    for (i = first; i <= last; i++)
    {
        r = host_basepal[i*3] - rgb[0];
        g = host_basepal[i*3+1] - rgb[1];
        b = host_basepal[i*3+2] - rgb[2];
        d = r*r + g*g + b*b;
        if (d < best)
        {
            best = d;
            cached_index = i;
        }
    }
    cached_value = value;
    cached_palette = host_basepal;
    cached_serial = v_palette_serial;
    return cached_index;
}

/* The owned-item cue on the crosshair (OpenMW apps/openmw/mwgui/windowmanagerimp.cpp setFocusObject +
 * hud.cpp setCrosshairOwned, settings "show owned" 2/3, "color crosshair owned" 1.0 0.15 0.15; the original game
 * gives no cue): the harvest side sets aw_crosshair_owned (1 while the thing under the crosshair is owned: a flag
 * already on its row, no search); aw_crosshair_owned_cue is dbg crosshair owned on/off (aw_photo.c). */
int (*aw_crosshair_owned)(void);
int aw_crosshair_owned_cue = 0;	/* off: the original's and OpenMW's default ("show owned" 0) */
static int V_CrosshairOwnedColour (void)
{
    static byte *cached_palette;
    static int cached_index = 254, cached_serial;
    int i, d, best = 2147483647, r, g, b;

    if (!host_basepal)
        return 254;
    if (host_basepal == cached_palette && v_palette_serial == cached_serial)
        return cached_index;
    for (i = 0; i < 255; i++)
    {
        r = host_basepal[i*3] - 255; g = host_basepal[i*3+1] - 38; b = host_basepal[i*3+2] - 38;
        d = r*r + g*g + b*b;
        if (d < best) { best = d; cached_index = i; }
    }
    cached_palette = host_basepal;
    cached_serial = v_palette_serial;
    return cached_index;
}

void AW_CrosshairDraw (int x, int y)
{
    int shape = AW_CrosshairStyle (1), colour = AW_CrosshairStyle (0), c, cx = x + 3, cy = y + 3;
    int owned = aw_crosshair_owned_cue && aw_crosshair_owned && aw_crosshair_owned ();

    if (!shape && !colour && !owned)
    {
        Draw_Character (x, y, '+');
        return;
    }
    if (cx < 4 || cy < 4 || cx + 5 > (int)vid.width || cy + 5 > (int)vid.height)
        return;
    c = owned ? V_CrosshairOwnedColour () : V_CrosshairColour (colour);
    switch (shape)
    {
    case 1:	/* open cross: four arms around a gap (the original's target.dds form) */
        Draw_Fill (cx - 4, cy, 3, 1, c); Draw_Fill (cx + 2, cy, 3, 1, c);
        Draw_Fill (cx, cy - 4, 1, 3, c); Draw_Fill (cx, cy + 2, 1, 3, c);
        break;
    case 2:	/* small cross */
        Draw_Fill (cx - 1, cy, 3, 1, c); Draw_Fill (cx, cy - 1, 1, 3, c);
        break;
    case 3:	/* dot */
        Draw_Fill (cx - 1, cy - 1, 3, 3, c);
        break;
    default:	/* the classic '+' form */
        Draw_Fill (cx - 2, cy, 5, 1, c); Draw_Fill (cx, cy - 2, 1, 5, c);
        break;
    }
}

cvar_t	gl_cshiftpercent = {"gl_cshiftpercent", "100", false};

float	v_dmg_time, v_dmg_roll, v_dmg_pitch;

extern	int			in_forward, in_forward2, in_back;


/*
===============
V_CalcRoll

Used by view and sv_user
===============
*/
vec3_t	forward, right, up;

float V_CalcRoll (vec3_t angles, vec3_t velocity)
{
    float	sign;
    float	side;
    float	value;

    AngleVectors (angles, forward, right, up);
    side = DotProduct (velocity, right);
    sign = side < 0 ? -1 : 1;
    side = fabs(side);

    value = cl_rollangle.value;
//	if (cl.inwater)
//		value *= 6;

    if (side < cl_rollspeed.value)
        side = side * value / cl_rollspeed.value;
    else
        side = value;

    return side*sign;

}


/*
===============
V_CalcBob

===============
*/
/* NOCLIP-BOB-DEFAULT-42: noclip has no walking bob and no movement roll unless aw_noclipwobble 1. The local
 * player's movetype decides, not only Quake's noclip_anglehack: the client clears that flag on every map load
 * (cl_parse.c serverinfo), so after a CHIM frame or region change, a save load or an arrival the player still
 * flew in noclip with the bob back on. Leaving noclip uses the player's own cl_bob and cl_rollangle again;
 * nothing is forced or saved. */
int V_NoclipSteady (void)
{
    if (aw_noclipwobble.value == 1)
        return 0;
    if (noclip_anglehack)
        return 1;
    return sv.active && svs.maxclients == 1 && svs.clients && svs.clients[0].edict &&
        AW_VanishMovetype (svs.clients[0].edict) == MOVETYPE_NOCLIP;   /* dbg vanish flies as noclip (DBG-VANISH-72) */
}

float V_CalcBob (void)
{
    float	bob;
    float	cycle;

    if(V_NoclipSteady())return 0;

    cycle = cl.time - (int)(cl.time/cl_bobcycle.value)*cl_bobcycle.value;
    cycle /= cl_bobcycle.value;
    if (cycle < cl_bobup.value)
        cycle = M_PI * cycle / cl_bobup.value;
    else
        cycle = M_PI + M_PI*(cycle-cl_bobup.value)/(1.0 - cl_bobup.value);

// bob is proportional to velocity in the xy plane
// (don't count Z, or jumping messes it up)

    bob = sqrt(cl.velocity[0]*cl.velocity[0] + cl.velocity[1]*cl.velocity[1]) * cl_bob.value;
//Con_Printf ("speed: %5.1f\n", Length(cl.velocity));
    bob = bob*0.3 + bob*0.7*Q_SinRad(cycle);
    if (bob > 4)
        bob = 4;
    else if (bob < -7)
        bob = -7;
    return bob;

}


//=============================================================================


cvar_t	aw_auto_center = {"aw_auto_center", "0", true};
cvar_t	v_centermove = {"v_centermove", "0.15", false};
cvar_t	v_centerspeed = {"v_centerspeed","500"};


static void V_BeginPitchDrift (qboolean explicit_request)
{
#if 1
    if (cl.laststop == cl.time && !explicit_request)
        return;		// something else is keeping it from drifting
#endif
    if (cl.nodrift || !cl.pitchvel)
    {
        cl.pitchvel = v_centerspeed.value;
        cl.nodrift = false;
        cl.driftmove = 0;
    }
}

static qboolean v_explicit_pitch_center;

void V_StartPitchDrift (void)
{
    /* lookspring is legacy automatic recentering; keep it opt-in. */
    if (aw_auto_center.value)
    {
        V_BeginPitchDrift (false);
        v_explicit_pitch_center = false;
    }
}

void V_CenterView_f (void)
{
    /* An explicit centerview command remains available with auto-center off. */
    V_BeginPitchDrift (true);
    v_explicit_pitch_center = !cl.nodrift && cl.pitchvel > 0;
}

qboolean V_ExplicitPitchCentering (void)
{
    return v_explicit_pitch_center;
}

void V_StopPitchDrift (void)
{
    v_explicit_pitch_center = false;
    cl.laststop = cl.time;
    cl.nodrift = true;
    cl.pitchvel = 0;
}

/*
===============
V_DriftPitch

Moves the client pitch angle towards cl.idealpitch sent by the server.

If the user is adjusting pitch manually, either with lookup/lookdown,
mlook and mouse, or klook and keyboard, pitch drifting is constantly stopped.

Drifting is enabled when the center view key is hit, mlook is released and
lookspring is non 0, or when
===============
*/
void V_DriftPitch (void)
{
    float		delta, move;

    /* dbg vanish flies as noclip: no pitch drift either (aw_vanish.h, DBG-VANISH-72) */
    if (noclip_anglehack || !cl.onground || cls.demoplayback ||
        (AW_VANISHED_EDICT () && AW_VanishMovetype ((edict_t *)AW_VANISHED_EDICT ()) == MOVETYPE_NOCLIP))
    {
        cl.driftmove = 0;
        cl.pitchvel = 0;
        v_explicit_pitch_center = false;
        return;
    }

    if (v_explicit_pitch_center && cl.pitchvel <= 0)
        v_explicit_pitch_center = false;

    /* Mouse-look is free-look unless the player explicitly requested center view. */
    if ((in_mlook.state & 1) && !v_explicit_pitch_center)
    {
        cl.nodrift = true;
        cl.driftmove = 0;
        cl.pitchvel = 0;
        return;
    }

    /* This is legacy Quake behaviour; stop automatic centering immediately
     * when disabled, including a drift already in progress. Explicit
     * centerview is tracked separately and is allowed to finish. */
    if (!aw_auto_center.value && !v_explicit_pitch_center)
    {
        cl.nodrift = true;
        cl.driftmove = 0;
        cl.pitchvel = 0;
        return;
    }

// don't count small mouse motion
    if (cl.nodrift)
    {
        if (!aw_auto_center.value)
        {
            cl.driftmove = 0;
            return;
        }
        if ( fabs(cl.cmd.forwardmove) < cl_forwardspeed.value)
            cl.driftmove = 0;
        else
            cl.driftmove += host_frametime;

        if ( cl.driftmove > v_centermove.value)
        {
            V_StartPitchDrift ();
        }
        return;
    }

    delta = cl.idealpitch - cl.viewangles[PITCH];

    if (!delta)
    {
        cl.pitchvel = 0;
        v_explicit_pitch_center = false;
        return;
    }

    move = host_frametime * cl.pitchvel;
    cl.pitchvel += host_frametime * v_centerspeed.value;

//Con_Printf ("move: %f (%f)\n", move, host_frametime);

    if (delta > 0)
    {
        if (move > delta)
        {
            cl.pitchvel = 0;
            move = delta;
        }
        cl.viewangles[PITCH] += move;
    }
    else if (delta < 0)
    {
        if (move > -delta)
        {
            cl.pitchvel = 0;
            move = -delta;
        }
        cl.viewangles[PITCH] -= move;
    }
    if (!cl.pitchvel)
        v_explicit_pitch_center = false;
}





/*
==============================================================================

                        PALETTE FLASHES

==============================================================================
*/


cshift_t	cshift_empty = { {130,80,50}, 0 };
cshift_t	cshift_water = { {35,80,130}, 128 };
cshift_t	cshift_slime = { {0,25,5}, 150 };
cshift_t	cshift_lava = { {255,80,0}, 150 };

cvar_t		v_gamma = {"gamma", "1", true};

byte		gammatable[256];	// palette is sent through this

#ifdef	GLQUAKE
byte		ramps[3][256];
float		v_blend[4];		// rgba 0.0 - 1.0
#endif	// GLQUAKE

void BuildGammaTable (float g)
{
    int		i, inf;

    if (g == 1.0)
    {
        for (i=0 ; i<256 ; i++)
            gammatable[i] = i;
        return;
    }

    for (i=0 ; i<256 ; i++)
    {
        inf = 255 * Q_GammaPow ( (i+0.5)/255.5 , g ) + 0.5;
        if (inf < 0)
            inf = 0;
        if (inf > 255)
            inf = 255;
        gammatable[i] = inf;
    }
}

/*
=================
V_CheckGamma
=================
*/
qboolean V_CheckGamma (void)
{
    static float oldgammavalue;

    if (v_gamma.value == oldgammavalue)
        return false;
    oldgammavalue = v_gamma.value;

    BuildGammaTable (v_gamma.value);
    vid.recalc_refdef = 1;				// force a surface cache flush

    return true;
}



/* DAMAGE-RED-HUE-67: the screen's red hue when the player takes damage, the original's hit overlay as Quake's damage
 * palette shift. OpenMW (mwgui/windowmanagerimp.cpp WindowManager::activateHitOverlay) shows the original's
 * textures\bm_player_hit_01 over the whole screen (textures\player_hit_01 over its middle without Bloodmoon) at full
 * strength on every loss of health (a blow, a spell, a fall, lava, drowning) and fades it out over half a second. That
 * texture, read from the game data on 18 November 2026: its colour 129 0 0 (alpha-weighted), its mean opacity 0.155
 * over the screen, so 40 of 256 here. Any drop of the player's health between two frames of one map starts it. */
#define HIT_HUE_R		129
#define HIT_HUE_G		0
#define HIT_HUE_B		0
#define HIT_HUE_PERCENT	40
#define HIT_HUE_SECONDS	0.5f
static float	damage_drop = 150;	/* 256ths a second the damage shift fades: Quake's 150, the hit hue's 80 */
static int		hit_health = -32768;
static double	hit_time;
static struct model_s	*hit_world;
/* ARENA-DUEL-NO-ANIMATIONS-78: in a cable duel the health is the duel fighter's (aw_ui.c), else the player's */
extern int (*aw_duel_bars)(float current[3], float maximum[3]);
static int V_Health (void)
{
    float now[3], most[3];
    if (aw_duel_bars && aw_duel_bars (now, most))
        return now[0] > 0 && now[0] < 1 ? 1 : (int)now[0];
    return cl.stats[STAT_HEALTH];
}
static void V_HitHue (void)
{
    int health = V_Health ();
    if (hit_health != -32768 && cl.worldmodel == hit_world && health < hit_health && cl.time >= hit_time
        && cl.time - hit_time < 1)
    {
        cl.cshifts[CSHIFT_DAMAGE].destcolor[0] = HIT_HUE_R;
        cl.cshifts[CSHIFT_DAMAGE].destcolor[1] = HIT_HUE_G;
        cl.cshifts[CSHIFT_DAMAGE].destcolor[2] = HIT_HUE_B;
        cl.cshifts[CSHIFT_DAMAGE].percent = HIT_HUE_PERCENT;
        damage_drop = HIT_HUE_PERCENT / HIT_HUE_SECONDS;
    }
    hit_health = health;
    hit_time = cl.time;
    hit_world = cl.worldmodel;
}

/*
===============
V_ParseDamage
===============
*/
void V_ParseDamage (void)
{
    int		armor, blood;
    vec3_t	from;
    int		i;
    vec3_t	forward, right, up;
    entity_t	*ent;
    float	side;
    float	count;

    damage_drop = 150;	/* Quake's own damage flash fades at its own rate */
    armor = MSG_ReadByte ();
    blood = MSG_ReadByte ();
    for (i=0 ; i<3 ; i++)
        from[i] = MSG_ReadCoord ();

    count = blood*0.5 + armor*0.5;
    if (count < 10)
        count = 10;

    cl.faceanimtime = cl.time + 0.2;		// but sbar face into pain frame

    cl.cshifts[CSHIFT_DAMAGE].percent += 3*count;
    if (cl.cshifts[CSHIFT_DAMAGE].percent < 0)
        cl.cshifts[CSHIFT_DAMAGE].percent = 0;
    if (cl.cshifts[CSHIFT_DAMAGE].percent > 150)
        cl.cshifts[CSHIFT_DAMAGE].percent = 150;

    if (armor > blood)
    {
        cl.cshifts[CSHIFT_DAMAGE].destcolor[0] = 200;
        cl.cshifts[CSHIFT_DAMAGE].destcolor[1] = 100;
        cl.cshifts[CSHIFT_DAMAGE].destcolor[2] = 100;
    }
    else if (armor)
    {
        cl.cshifts[CSHIFT_DAMAGE].destcolor[0] = 220;
        cl.cshifts[CSHIFT_DAMAGE].destcolor[1] = 50;
        cl.cshifts[CSHIFT_DAMAGE].destcolor[2] = 50;
    }
    else
    {
        cl.cshifts[CSHIFT_DAMAGE].destcolor[0] = 255;
        cl.cshifts[CSHIFT_DAMAGE].destcolor[1] = 0;
        cl.cshifts[CSHIFT_DAMAGE].destcolor[2] = 0;
    }

//
// calculate view angle kicks
//
    ent = &cl_entities[cl.viewentity];

    VectorSubtract (from, ent->origin, from);
    VectorNormalize (from);

    AngleVectors (ent->angles, forward, right, up);

    side = DotProduct (from, right);
    v_dmg_roll = count*side*v_kickroll.value;

    side = DotProduct (from, forward);
    v_dmg_pitch = count*side*v_kickpitch.value;

    v_dmg_time = v_kicktime.value;
}


/*
==================
V_cshift_f
==================
*/
void V_cshift_f (void)
{
    cshift_empty.destcolor[0] = atoi(Cmd_Argv(1));
    cshift_empty.destcolor[1] = atoi(Cmd_Argv(2));
    cshift_empty.destcolor[2] = atoi(Cmd_Argv(3));
    cshift_empty.percent = atoi(Cmd_Argv(4));
}


/*
==================
V_BonusFlash_f

When you run over an item, the server sends this command
==================
*/
void V_BonusFlash_f (void)
{
    cl.cshifts[CSHIFT_BONUS].destcolor[0] = 215;
    cl.cshifts[CSHIFT_BONUS].destcolor[1] = 186;
    cl.cshifts[CSHIFT_BONUS].destcolor[2] = 69;
    cl.cshifts[CSHIFT_BONUS].percent = 50;
}

/*
=============
V_SetContentsColor

Underwater, lava, etc each has a color shift
=============
*/
void V_SetContentsColor (int contents)
{
    /* Lava (aw_lava.c): the blood-red tint when the eye or the player's feet are
     * in lava, deepening with time; replaces id's orange cshift_lava preset. */
    if (AW_LavaContentsShift (contents, cl.cshifts[CSHIFT_CONTENTS].destcolor,
                              &cl.cshifts[CSHIFT_CONTENTS].percent))
        return;
    switch (contents)
    {
    case CONTENTS_EMPTY:
    case CONTENTS_SOLID:
        cl.cshifts[CSHIFT_CONTENTS] = cshift_empty;
        break;
    case CONTENTS_LAVA:
        cl.cshifts[CSHIFT_CONTENTS] = cshift_lava;
        break;
    case CONTENTS_SLIME:
        cl.cshifts[CSHIFT_CONTENTS] = cshift_slime;
        break;
    default:
        cl.cshifts[CSHIFT_CONTENTS] = cshift_water;
    }
}

/*
=============
V_CalcPowerupCshift
=============
*/
int (*aw_view_tint)(int rgb[3], int *percent);
/* THUNDER-FLASH-NOT-DRAWN-70: a lightning strike's flash outdoors (aw_weathersnd.c AW_WeatherFlashTint), on the same
 * slot when no magic shell tints the view; the script's fade stays the last shift over it. NULL: none. */
int (*aw_view_flash)(int rgb[3], int *percent);
void V_CalcPowerupCshift (void)
{
    /* AmiWind has no Quake power-ups: the slot carries the player's own held magic shell seen from his eyes, a tint of
     * the effect's colour (aw_magic.c; MAGIC-SHELL-EGG-STYLE-67) */
    if (aw_view_tint && aw_view_tint (cl.cshifts[CSHIFT_POWERUP].destcolor, &cl.cshifts[CSHIFT_POWERUP].percent))
        return;
    if (aw_view_flash && aw_view_flash (cl.cshifts[CSHIFT_POWERUP].destcolor, &cl.cshifts[CSHIFT_POWERUP].percent))
        return;
    if (cl.items & IT_QUAD)
    {
        cl.cshifts[CSHIFT_POWERUP].destcolor[0] = 0;
        cl.cshifts[CSHIFT_POWERUP].destcolor[1] = 0;
        cl.cshifts[CSHIFT_POWERUP].destcolor[2] = 255;
        cl.cshifts[CSHIFT_POWERUP].percent = 30;
    }
    else if (cl.items & IT_SUIT)
    {
        cl.cshifts[CSHIFT_POWERUP].destcolor[0] = 0;
        cl.cshifts[CSHIFT_POWERUP].destcolor[1] = 255;
        cl.cshifts[CSHIFT_POWERUP].destcolor[2] = 0;
        cl.cshifts[CSHIFT_POWERUP].percent = 20;
    }
    else if (cl.items & IT_INVISIBILITY)
    {
        cl.cshifts[CSHIFT_POWERUP].destcolor[0] = 100;
        cl.cshifts[CSHIFT_POWERUP].destcolor[1] = 100;
        cl.cshifts[CSHIFT_POWERUP].destcolor[2] = 100;
        cl.cshifts[CSHIFT_POWERUP].percent = 100;
    }
    else if (cl.items & IT_INVULNERABILITY)
    {
        cl.cshifts[CSHIFT_POWERUP].destcolor[0] = 255;
        cl.cshifts[CSHIFT_POWERUP].destcolor[1] = 255;
        cl.cshifts[CSHIFT_POWERUP].destcolor[2] = 0;
        cl.cshifts[CSHIFT_POWERUP].percent = 30;
    }
    else
        cl.cshifts[CSHIFT_POWERUP].percent = 0;
}

/* MWSCRIPT-GAP-FUNCTIONS-62: FadeIn / FadeOut / FadeTo (OpenMW 0.51 miscextensions.cpp OpFadeIn, OpFadeOut, OpFadeTo;
 * mwgui/screenfader.cpp: from the fade of the moment to the new one over the given seconds, at once with none). The
 * screen's black, 0 none .. 1 black, as the last palette shift (CSHIFT_FADE): no pixel work, the palette alone. Kept
 * outside cl, so a map change between a FadeOut and its FadeIn keeps the screen dark. */
static float fade_from, fade_to, fade_now, fade_seconds, fade_elapsed;
void V_ScreenFade (float target, float seconds)
{
    if (target < 0) target = 0;
    if (target > 1) target = 1;
    fade_from = fade_now; fade_to = target; fade_elapsed = 0;
    fade_seconds = seconds > 0 ? seconds : 0;
}
float V_ScreenFadeLevel (void) {return fade_now;}
float V_ScreenFadeTarget (void) {return fade_to;}
static void V_ScreenFadeUpdate (void)
{
    if (fade_now != fade_to)
    {
        fade_elapsed += host_frametime;
        fade_now = fade_seconds > 0 && fade_elapsed < fade_seconds ?
                   fade_from + (fade_to - fade_from) * fade_elapsed / fade_seconds : fade_to;
    }
    cl.cshifts[CSHIFT_FADE].destcolor[0] = cl.cshifts[CSHIFT_FADE].destcolor[1] = cl.cshifts[CSHIFT_FADE].destcolor[2] = 0;
    cl.cshifts[CSHIFT_FADE].percent = (int)(fade_now * 256);
}

/*
=============
V_CalcBlend
=============
*/
#ifdef	GLQUAKE
void V_CalcBlend (void)
{
    float	r, g, b, a, a2;
    int		j;

    r = 0;
    g = 0;
    b = 0;
    a = 0;

    for (j=0 ; j<NUM_CSHIFTS ; j++)
    {
        if (!gl_cshiftpercent.value)
            continue;

        a2 = ((cl.cshifts[j].percent * gl_cshiftpercent.value) / 100.0) / 255.0;

//		a2 = cl.cshifts[j].percent/255.0;
        if (!a2)
            continue;
        a = a + a2*(1-a);
//Con_Printf ("j:%i a:%f\n", j, a);
        a2 = a2/a;
        r = r*(1-a2) + cl.cshifts[j].destcolor[0]*a2;
        g = g*(1-a2) + cl.cshifts[j].destcolor[1]*a2;
        b = b*(1-a2) + cl.cshifts[j].destcolor[2]*a2;
    }

    v_blend[0] = r/255.0;
    v_blend[1] = g/255.0;
    v_blend[2] = b/255.0;
    v_blend[3] = a;
    if (v_blend[3] > 1)
        v_blend[3] = 1;
    if (v_blend[3] < 0)
        v_blend[3] = 0;
}
#endif

/*
=============
V_UpdatePalette
=============
*/
#ifdef	GLQUAKE
void V_UpdatePalette (void)
{
    int		i, j;
    qboolean	new;
    byte	*basepal, *newpal;
    byte	pal[768];
    float	r,g,b,a;
    int		ir, ig, ib;
    qboolean force;

    V_CalcPowerupCshift ();
    V_ScreenFadeUpdate ();

    new = false;

    for (i=0 ; i<NUM_CSHIFTS ; i++)
    {
        if (cl.cshifts[i].percent != cl.prev_cshifts[i].percent)
        {
            new = true;
            cl.prev_cshifts[i].percent = cl.cshifts[i].percent;
        }
        for (j=0 ; j<3 ; j++)
            if (cl.cshifts[i].destcolor[j] != cl.prev_cshifts[i].destcolor[j])
            {
                new = true;
                cl.prev_cshifts[i].destcolor[j] = cl.cshifts[i].destcolor[j];
            }
    }

// drop the damage value
    cl.cshifts[CSHIFT_DAMAGE].percent -= host_frametime*damage_drop;
    if (cl.cshifts[CSHIFT_DAMAGE].percent <= 0)
        cl.cshifts[CSHIFT_DAMAGE].percent = 0;

// drop the bonus value
    cl.cshifts[CSHIFT_BONUS].percent -= host_frametime*100;
    if (cl.cshifts[CSHIFT_BONUS].percent <= 0)
        cl.cshifts[CSHIFT_BONUS].percent = 0;

    force = V_CheckGamma ();
    if (!new && !force)
        return;

    V_CalcBlend ();

    a = v_blend[3];
    r = 255*v_blend[0]*a;
    g = 255*v_blend[1]*a;
    b = 255*v_blend[2]*a;

    a = 1-a;
    for (i=0 ; i<256 ; i++)
    {
        ir = i*a + r;
        ig = i*a + g;
        ib = i*a + b;
        if (ir > 255)
            ir = 255;
        if (ig > 255)
            ig = 255;
        if (ib > 255)
            ib = 255;

        ramps[0][i] = gammatable[ir];
        ramps[1][i] = gammatable[ig];
        ramps[2][i] = gammatable[ib];
    }

    basepal = host_basepal;
    newpal = pal;

    for (i=0 ; i<256 ; i++)
    {
        ir = basepal[0];
        ig = basepal[1];
        ib = basepal[2];
        basepal += 3;

        newpal[0] = ramps[0][ir];
        newpal[1] = ramps[1][ig];
        newpal[2] = ramps[2][ib];
        newpal += 3;
    }

    VID_ShiftPalette (pal);
}
#else	// !GLQUAKE
/* aw_ui.c (LOADING-BAR-GOLD-NOT-PINK-73), declared here and there, not in a header a CHIM stage keys */
int AW_UIHeldInks(byte *pal,const byte *gamma);
void V_UpdatePalette (void)
{
    int		i, j;
    qboolean	new;
    byte	*basepal, *newpal, *menupal;
    static byte *previous_palette;
    static qboolean previous_menu;
    static qboolean frozen_palette;
    static int previous_serial;
    static byte shown_palette[768];   /* the palette last shown (gamma and shifts in) */
    static qboolean shown_valid;
    byte	pal[768];
    int		r,g,b;
    qboolean force;

    /* The framebuffer retains its already displayed water/damage/gamma colours
     * until the destination is ready. Force a fresh world palette on release.
     * LOADING-BAR-GOLD-NOT-PINK-73: once, as the held frame begins, the loading
     * bar's colours go into entries the frame does not use (aw_ui.c
     * AW_UIHeldInks); every other entry keeps the colour it was shown in. */
    if(AW_LoadingFrozen()){
        if(!frozen_palette && shown_valid){
            memcpy(pal,shown_palette,sizeof(pal));
            if(AW_UIHeldInks(pal,gammatable))VID_ShiftPalette(pal);
        }
        frozen_palette=true;return;
    }
    V_HitHue ();
    V_CalcPowerupCshift ();
    V_ScreenFadeUpdate ();

    new = false;

    for (i=0 ; i<NUM_CSHIFTS ; i++)
    {
        if (cl.cshifts[i].percent != cl.prev_cshifts[i].percent)
        {
            new = true;
            cl.prev_cshifts[i].percent = cl.cshifts[i].percent;
        }
        for (j=0 ; j<3 ; j++)
            if (cl.cshifts[i].destcolor[j] != cl.prev_cshifts[i].destcolor[j])
            {
                new = true;
                cl.prev_cshifts[i].destcolor[j] = cl.cshifts[i].destcolor[j];
            }
    }

// drop the damage value
    cl.cshifts[CSHIFT_DAMAGE].percent -= host_frametime*damage_drop;
    if (cl.cshifts[CSHIFT_DAMAGE].percent <= 0)
        cl.cshifts[CSHIFT_DAMAGE].percent = 0;

// drop the bonus value
    cl.cshifts[CSHIFT_BONUS].percent -= host_frametime*100;
    if (cl.cshifts[CSHIFT_BONUS].percent <= 0)
        cl.cshifts[CSHIFT_BONUS].percent = 0;

    force = V_CheckGamma ();
    if(frozen_palette){force=true;frozen_palette=false;}
    menupal=AW_MoviePalette();if(!menupal)menupal=AW_UIMenuPalette();basepal=menupal?menupal:host_basepal;
    if(basepal!=previous_palette){force=true;previous_palette=basepal;}
    /* a palette set wrote another palette into host_basepal (aw_palset.c, PALETTE-PER-AREA-72): same pointer, new colours */
    if(v_palette_serial!=previous_serial){force=true;previous_serial=v_palette_serial;}
    /* A death prompt uses host_basepal itself: pointer identity alone cannot
     * detect entering/leaving the unshifted UI palette. */
    if((menupal!=NULL)!=previous_menu){force=true;previous_menu=menupal!=NULL;}
    if (!new && !force)return;
    newpal = pal;

    for (i=0 ; i<256 ; i++)
    {
        r = basepal[0];
        g = basepal[1];
        b = basepal[2];
        basepal += 3;

        for (j=0 ; !menupal && j<NUM_CSHIFTS ; j++)
        {
            r += (cl.cshifts[j].percent*(cl.cshifts[j].destcolor[0]-r))>>8;
            g += (cl.cshifts[j].percent*(cl.cshifts[j].destcolor[1]-g))>>8;
            b += (cl.cshifts[j].percent*(cl.cshifts[j].destcolor[2]-b))>>8;
        }

        newpal[0] = gammatable[r];
        newpal[1] = gammatable[g];
        newpal[2] = gammatable[b];
        newpal += 3;
    }

    memcpy(shown_palette,pal,sizeof(pal));shown_valid=true;
    VID_ShiftPalette (pal);
}
#endif	// !GLQUAKE


/*
==============================================================================

                        VIEW RENDERING

==============================================================================
*/

float angledelta (float a)
{
    a = anglemod(a);
    if (a > 180)
        a -= 360;
    return a;
}

/*
==================
CalcGunAngle
==================
*/
void CalcGunAngle (void)
{
    float	yaw, pitch, move;
    static float oldyaw = 0;
    static float oldpitch = 0;

    yaw = r_refdef.viewangles[YAW];
    pitch = -r_refdef.viewangles[PITCH];

    yaw = angledelta(yaw - r_refdef.viewangles[YAW]) * 0.4;
    if (yaw > 10)
        yaw = 10;
    if (yaw < -10)
        yaw = -10;
    pitch = angledelta(-pitch - r_refdef.viewangles[PITCH]) * 0.4;
    if (pitch > 10)
        pitch = 10;
    if (pitch < -10)
        pitch = -10;
    move = host_frametime*20;
    if (yaw > oldyaw)
    {
        if (oldyaw + move < yaw)
            yaw = oldyaw + move;
    }
    else
    {
        if (oldyaw - move > yaw)
            yaw = oldyaw - move;
    }

    if (pitch > oldpitch)
    {
        if (oldpitch + move < pitch)
            pitch = oldpitch + move;
    }
    else
    {
        if (oldpitch - move > pitch)
            pitch = oldpitch - move;
    }

    oldyaw = yaw;
    oldpitch = pitch;

    cl.viewent.angles[YAW] = r_refdef.viewangles[YAW] + yaw;
    /* FP-FOREARMS-BELOW-VIEW-61: the first-person neck turns the arms by aw_fp_neck of the view's pitch */
    cl.viewent.angles[PITCH] = - (V_FirstPersonPitch (r_refdef.viewangles[PITCH],
                                                      aw_fp_view.value == 0 ? 1 : V_FP_NECK) + pitch);

    cl.viewent.angles[ROLL] -= v_idlescale.value * Q_SinRad(cl.time*v_iroll_cycle.value) * v_iroll_level.value;
    cl.viewent.angles[PITCH] -= v_idlescale.value * Q_SinRad(cl.time*v_ipitch_cycle.value) * v_ipitch_level.value;
    cl.viewent.angles[YAW] -= v_idlescale.value * Q_SinRad(cl.time*v_iyaw_cycle.value) * v_iyaw_level.value;
}

/*
==============
V_BoundOffsets
==============
*/
void V_BoundOffsets (void)
{
    entity_t	*ent;

    ent = &cl_entities[cl.viewentity];

// absolutely bound refresh reletive to entity clipping hull
// so the view can never be inside a solid wall

    if (r_refdef.vieworg[0] < ent->origin[0] - 14)
        r_refdef.vieworg[0] = ent->origin[0] - 14;
    else if (r_refdef.vieworg[0] > ent->origin[0] + 14)
        r_refdef.vieworg[0] = ent->origin[0] + 14;
    if (r_refdef.vieworg[1] < ent->origin[1] - 14)
        r_refdef.vieworg[1] = ent->origin[1] - 14;
    else if (r_refdef.vieworg[1] > ent->origin[1] + 14)
        r_refdef.vieworg[1] = ent->origin[1] + 14;
    if (r_refdef.vieworg[2] < ent->origin[2] - 22)
        r_refdef.vieworg[2] = ent->origin[2] - 22;
    else if (r_refdef.vieworg[2] > ent->origin[2] + 30)
        r_refdef.vieworg[2] = ent->origin[2] + 30;
}

/*
==============
V_AddIdle

Idle swaying
==============
*/
void V_AddIdle (void)
{
    r_refdef.viewangles[ROLL] += v_idlescale.value * Q_SinRad(cl.time*v_iroll_cycle.value) * v_iroll_level.value;
    r_refdef.viewangles[PITCH] += v_idlescale.value * Q_SinRad(cl.time*v_ipitch_cycle.value) * v_ipitch_level.value;
    r_refdef.viewangles[YAW] += v_idlescale.value * Q_SinRad(cl.time*v_iyaw_cycle.value) * v_iyaw_level.value;
}


/* FP-WEAPON-SWAY-61: the per-frame cost of the sway's arithmetic on this machine: N rounds of what a frame runs for
 * it (V_CalcBob: one square root and one sine; CalcGunAngle's three idle sines; V_AddIdle's three sines; the stride
 * sway), timed with the system clock; the view state is put back after. Returns microseconds per round. The sines
 * are Q_SinRad's table (mathlib.c), not the FPU's fsin, which the 68040 does not have. */
double V_SwayBench (int n)
{
    vec3_t	saved_view, saved_angles, saved_origin;
    double	t0, t1;
    float	bob, sink = 0;
    int		i;

    if (n < 1)
        n = 1;
    VectorCopy (r_refdef.viewangles, saved_view);
    VectorCopy (cl.viewent.angles, saved_angles);
    VectorCopy (cl.viewent.origin, saved_origin);
    t0 = Sys_FloatTime ();
    for (i = 0; i < n; i++)
    {
        bob = V_CalcBob ();
        CalcGunAngle ();
        V_AddIdle ();
        cl.viewent.origin[0] += bob*0.4;
        sink += bob + cl.viewent.angles[ROLL];
    }
    t1 = Sys_FloatTime ();
    VectorCopy (saved_view, r_refdef.viewangles);
    VectorCopy (saved_angles, cl.viewent.angles);
    VectorCopy (saved_origin, cl.viewent.origin);
    if (sink == 12345.678f)
        Con_Printf (" ");
    return (t1 - t0) * 1e6 / n;
}

/*
==============
V_CalcViewRoll

Roll is induced by movement and damage
==============
*/
void V_CalcViewRoll (void)
{
    float		side;

    side = V_NoclipSteady () ? 0 :
        V_CalcRoll (cl_entities[cl.viewentity].angles, cl.velocity);
    r_refdef.viewangles[ROLL] += side;

    if (v_dmg_time > 0)
    {
        r_refdef.viewangles[ROLL] += v_dmg_time/v_kicktime.value*v_dmg_roll;
        r_refdef.viewangles[PITCH] += v_dmg_time/v_kicktime.value*v_dmg_pitch;
        v_dmg_time -= host_frametime;
    }

    if (V_Health () <= 0 && !(aw_view_camera && chase_active.value))
    {
        r_refdef.viewangles[ROLL] = 80;	// dead view angle (kept by the first-person death view)
        return;
    }

}


/*
==================
V_CalcIntermissionRefdef

==================
*/
void V_CalcIntermissionRefdef (void)
{
    entity_t	*ent, *view;
    float		old;

// ent is the player model (visible when out of body)
    ent = &cl_entities[cl.viewentity];
// view is the weapon model (only visible from inside body)
    view = &cl.viewent;

    VectorCopy (ent->origin, r_refdef.vieworg);
    VectorCopy (ent->angles, r_refdef.viewangles);
    view->model = NULL;

// allways idle in intermission
    old = v_idlescale.value;
    v_idlescale.value = 1;
    V_AddIdle ();
    v_idlescale.value = old;
}

/*
==================
V_CalcRefdef

==================
*/
/* SNEAK-58: the eye's drop while sneaking (aw_move.c sets it; NULL in fixtures without it): 1 sneaking, 0 standing.
 * The view eases down and up over SNEAK_EASE seconds. The drop is a quarter of the eye's height above the feet, an
 * approximation of the original's lower view until a measured comparison gives the number. */
float (*aw_view_sneak)(void);
#define SNEAK_DROP .25f
#define SNEAK_EASE .2f
static float sneak_drop(void) {
    static float amount;static double last;float want=aw_view_sneak && aw_view_sneak()>0?1:0,step;
    edict_t *p=sv.active && svs.maxclients==1 && svs.clients?svs.clients[0].edict:NULL;
    step=last>0 && cl.time>last?(float)(cl.time-last)/SNEAK_EASE:1;last=cl.time;
    if(step>1)step=1;
    amount+=want>amount?(want-amount<step?want-amount:step):-(amount-want<step?amount-want:step);
    return p?amount*SNEAK_DROP*(p->v.view_ofs[2]-p->v.mins[2]):0;
}
void V_CalcRefdef (void)
{
    float sneak_offset;
    entity_t	*ent, *view;
    int			i;
    vec3_t		forward, right, up;
    vec3_t		angles;
    float		bob, depth_bob;
    static float oldz = 0;

    V_DriftPitch ();

// ent is the player model (visible when out of body)
    ent = &cl_entities[cl.viewentity];
// view is the weapon model (only visible from inside body)
    view = &cl.viewent;


// transform the view offset by the model's matrix to get the offset from
// model origin for the view
    ent->angles[YAW] = cl.viewangles[YAW];	// the model should face
                                        // the view dir
    ent->angles[PITCH] = -cl.viewangles[PITCH];	// the model should face
                                        // the view dir


    /* Preserve the locally simulated sub-unit eye offset; the legacy network
     * byte quantizes it. Collision dimensions and movement bob are unchanged. */
    if(sv.active && svs.maxclients==1 && svs.clients[0].edict)
        cl.viewheight=svs.clients[0].edict->v.view_ofs[2];
    bob = V_CalcBob ();

// refresh position
    VectorCopy (ent->origin, r_refdef.vieworg);
    sneak_offset=sneak_drop();
    r_refdef.vieworg[2] += cl.viewheight + bob - sneak_offset;

// never let it sit exactly on a node line, because a water plane can
// dissapear when viewed with the eye exactly on it.
// the server protocol only specifies to 1/16 pixel, so add 1/32 in each axis
    r_refdef.vieworg[0] += 1.0/32;
    r_refdef.vieworg[1] += 1.0/32;
    r_refdef.vieworg[2] += 1.0/32;

    VectorCopy (cl.viewangles, r_refdef.viewangles);
    V_CalcViewRoll ();
    V_AddIdle ();

// offsets
    angles[PITCH] = -ent->angles[PITCH];	// because entity pitches are
                                            //  actually backward
    angles[YAW] = ent->angles[YAW];
    angles[ROLL] = ent->angles[ROLL];

    AngleVectors (angles, forward, right, up);

    for (i=0 ; i<3 ; i++)
        r_refdef.vieworg[i] += scr_ofsx.value*forward[i]
            + scr_ofsy.value*right[i]
            + scr_ofsz.value*up[i];


    V_BoundOffsets ();

// set up gun position
    VectorCopy (cl.viewangles, view->angles);

    CalcGunAngle ();

    VectorCopy (ent->origin, view->origin);
    view->origin[2] += cl.viewheight - sneak_offset;   /* the hands follow the lowered eye (SNEAK-58) */

    /* The authored torch includes proximal arm geometry behind the alias near
     * plane. Forward stride bob reveals those cut ends, especially running.
     * Retain eye/vertical bob and the shared model/emitter transform. Only
     * explicit legacy mode moves the equipped torch in view-local depth. */
    depth_bob = (!AW_TorchEquipped() || aw_torch_depth_bob.value == 1) ? bob : 0;
    /* FP-WEAPON-SWAY-61: Morrowind stiff keeps the hands still on the screen: they follow the eye's height (the same
     * bob as the eye, so no motion against it) without the forward stride sway of their own */
    aw_fp_stiff = aw_fp_sway.value == 2;
    if (aw_fp_stiff)
        depth_bob = 0;

    for (i=0 ; i<3 ; i++)
    {
        view->origin[i] += forward[i]*depth_bob*0.4;
//		view->origin[i] += right[i]*bob*0.4;
//		view->origin[i] += up[i]*bob*0.8;
    }
    view->origin[2] += bob;

// fudge position around to keep amount of weapon visible
// roughly equal with different FOV

#if 0
    if (cl.model_precache[cl.stats[STAT_WEAPON]] && strcmp (cl.model_precache[cl.stats[STAT_WEAPON]]->name,  "progs/v_shot2.mdl"))
#endif
    if (scr_viewsize.value == 110)
        view->origin[2] += 1;
    else if (scr_viewsize.value == 100)
        view->origin[2] += 2;
    else if (scr_viewsize.value == 90)
        view->origin[2] += 1;
    else if (scr_viewsize.value == 80)
        view->origin[2] += 0.5;

    view->model = cl.model_precache[cl.stats[STAT_WEAPON]];
    view->frame = cl.stats[STAT_WEAPONFRAME];
    view->colormap = vid.colormap;

// set up the refresh position
    VectorAdd (r_refdef.viewangles, cl.punchangle, r_refdef.viewangles);
    /* PLAYER-LOOK-RANGE-ORIGINAL-76: the damage kick (V_CalcViewRoll), the idle sway (V_AddIdle) and the punch (a
     * shield block's -4, aw_combat.c) are added to a pitch already at the look range's end; past 90 the drawn view
     * would tip over the top (its forward behind the eye, its up upside down). It stops at the range's end, as
     * OpenMW's camera never passes its limit (camera.cpp setPitch). */
    r_refdef.viewangles[PITCH] = AW_LOOK_CLAMP(r_refdef.viewangles[PITCH]);

// smooth out stair step ups
    if (cl.onground && ent->origin[2] - oldz > 0)
    {
        float steptime;

        steptime = cl.time - cl.oldtime;
        if (steptime < 0)
    //FIXME		I_Error ("steptime < 0");
            steptime = 0;

        oldz += steptime * 80;
        if (oldz > ent->origin[2])
            oldz = ent->origin[2];
        if (ent->origin[2] - oldz > 12)
            oldz = ent->origin[2] - 12;
        r_refdef.vieworg[2] += oldz - ent->origin[2];
        view->origin[2] += oldz - ent->origin[2];
    }
    else
        oldz = ent->origin[2];

    if (chase_active.value && !(aw_view_camera && aw_view_camera ()))
        Chase_Update ();
}

/*
==================
V_RenderView

The player's clipping box goes from (-16 -16 -24) to (16 16 32) from
the entity origin, so any view position inside that will be valid
==================
*/
extern vrect_t	scr_vrect;

/* Presentation camera changes last only for this renderer call. Restoring
 * immediately also handles paused frames, cancellation and stereo passes. */
void V_RenderCameraView(void)
{
    vec3_t origin,angles;int preview;
    AW_HalloweenCamera(r_refdef.vieworg,r_refdef.viewangles);     /* dbg halloween's camera director */
    VectorCopy(r_refdef.vieworg,origin);VectorCopy(r_refdef.viewangles,angles);
    preview=AW_DayGalleryView(r_refdef.vieworg,r_refdef.viewangles);
    R_RenderView ();
    if(preview){
        VectorCopy(origin,r_refdef.vieworg);VectorCopy(angles,r_refdef.viewangles);
    }
}

void V_RenderView (void)
{
    if (con_forcedup)
        return;
    if (aw_view_frame)
        aw_view_frame ();

// don't allow cheats in multiplayer
    if (cl.maxclients > 1)
    {
        Cvar_Set ("scr_ofsx", "0");
        Cvar_Set ("scr_ofsy", "0");
        Cvar_Set ("scr_ofsz", "0");
    }

    if (cl.intermission)
    {	// intermission / finale rendering
        V_CalcIntermissionRefdef ();
    }
    else
    {
        if (!cl.paused /* && (sv.maxclients > 1 || key_dest == key_game) */ )
            V_CalcRefdef ();
    }

    AW_TorchUpdate ();
    R_PushDlights ();

    if (lcd_x.value)
    {
        //
        // render two interleaved views
        //
        int		i;

        vid.rowbytes <<= 1;
        vid.aspect *= 0.5;

        r_refdef.viewangles[YAW] -= lcd_yaw.value;
        for (i=0 ; i<3 ; i++)
            r_refdef.vieworg[i] -= right[i]*lcd_x.value;
        V_RenderCameraView ();

        vid.buffer += vid.rowbytes>>1;

        R_PushDlights ();

        r_refdef.viewangles[YAW] += lcd_yaw.value*2;
        for (i=0 ; i<3 ; i++)
            r_refdef.vieworg[i] += 2*right[i]*lcd_x.value;
        V_RenderCameraView ();

        vid.buffer -= vid.rowbytes>>1;

        r_refdef.vrect.height <<= 1;

        vid.rowbytes >>= 1;
        vid.aspect *= 2;
    }
    else
    {
        V_RenderCameraView ();
    }

#ifndef GLQUAKE
    /* the flames over the held torch and light are projected as their models are (FP-FOREARMS-BELOW-VIEW-61) */
    R_FirstPersonProjection (1);
    AW_TorchDraw ();
    AW_HeldLightDraw ();    /* a held candle, candlestick or lantern: its own flames (HELD-LIGHT-OWN-MODEL-61) */
    R_FirstPersonProjection (0);
    {
        /* dbg companion pick: 2 = drawn red over a pickable NPC, 1 = picking
         * (crosshair shown even when off), 0 = normal (aw_companion.c). */
        int x = scr_vrect.x + scr_vrect.width/2 + cl_crossx.value;
        int y = scr_vrect.y + scr_vrect.height/2 + cl_crossy.value;
        int inspect = aw_inspect_crosshair && aw_inspect_crosshair ();
        int pick = inspect ? 2 : aw_companion_crosshair ? aw_companion_crosshair (x, y) : 0;
        /* PHOTO-CROSSHAIR-51: nothing over a clean frame: photo mode (its crosshair 0), the
         * hidden HUD (Ctrl+Alt+H, UI-HUD-TOGGLE-KEY-51), the vanity and dbg cam orbits and death. */
        int clean = AW_PlayerDead () || aw_hud_hidden || (aw_view_orbiting && aw_view_orbiting ());
        clean = clean || AW_LightTestActive ();   /* LIGHTTEST-MAP-67: nothing over the light test corridor */
        /* Inspection uses the rendered camera centre, in either perspective; cosmetic
         * crosshair offsets must not move it. It is the player's crosshair (Options style,
         * crosshair on/off), so it follows the same rules (OPTIONS-CROSSHAIR-STYLE-48). */
        if (inspect && !clean && crosshair.value)
            AW_CrosshairDraw (scr_vrect.x + scr_vrect.width/2 - 3,
                              scr_vrect.y + scr_vrect.height/2 - 3);
        /* No crosshair while dead (PLAYER-DEATH-LIMBO-35) or behind the player (chase camera:
         * OpenMW camera.lua updateCrosshair shows it in first person only). */
        if (!clean && !chase_active.value)
        {
            if (pick == 1)
                Draw_Character (x, y, '+');
            else if (pick == 0)
            {
                if (crosshair.value)
                    AW_CrosshairDraw (x, y);
            }
        }
    }
#endif

}

//============================================================================

/*
=============
V_Init
=============
*/
void V_Init (void)
{
    Cmd_AddCommand ("v_cshift", V_cshift_f);
    Cmd_AddCommand ("bf", V_BonusFlash_f);
    Cmd_AddCommand ("centerview", V_CenterView_f);

    Cvar_RegisterVariable (&lcd_x);
    Cvar_RegisterVariable (&lcd_yaw);

    Cvar_RegisterVariable (&aw_auto_center);
    Cvar_RegisterVariable (&v_centermove);
    Cvar_RegisterVariable (&v_centerspeed);

    Cvar_RegisterVariable (&v_iyaw_cycle);
    Cvar_RegisterVariable (&v_iroll_cycle);
    Cvar_RegisterVariable (&v_ipitch_cycle);
    Cvar_RegisterVariable (&v_iyaw_level);
    Cvar_RegisterVariable (&v_iroll_level);
    Cvar_RegisterVariable (&v_ipitch_level);

    Cvar_RegisterVariable (&v_idlescale);
    Cvar_RegisterVariable (&crosshair);
    Cvar_RegisterVariable (&cl_crossx);
    Cvar_RegisterVariable (&cl_crossy);
    Cvar_RegisterVariable (&gl_cshiftpercent);

    Cvar_RegisterVariable (&scr_ofsx);
    Cvar_RegisterVariable (&scr_ofsy);
    Cvar_RegisterVariable (&scr_ofsz);
    Cvar_RegisterVariable (&cl_rollspeed);
    Cvar_RegisterVariable (&cl_rollangle);
    Cvar_RegisterVariable (&cl_bob);
    Cvar_RegisterVariable (&cl_bobcycle);
    Cvar_RegisterVariable (&cl_bobup);
    Cvar_RegisterVariable (&aw_torch_depth_bob);
    Cvar_RegisterVariable (&aw_fp_sway);
    Cvar_RegisterVariable (&aw_fp_view);
    Cvar_RegisterVariable (&aw_noclipwobble);

    Cvar_RegisterVariable (&v_kicktime);
    Cvar_RegisterVariable (&v_kickroll);
    Cvar_RegisterVariable (&v_kickpitch);

    BuildGammaTable (1.0);	// no gamma yet
    Cvar_RegisterVariable (&v_gamma);
}
