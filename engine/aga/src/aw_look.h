/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_look.h: the player's look range, the one place every clamp of the view's pitch reads (PLAYER-LOOK-RANGE-ORIGINAL-76,
 * v0.0.76). Quake's view angles: the pitch in degrees, positive looks down.
 *
 * The original as OpenMW draws it looks almost straight up and straight down: OpenMW 0.51 apps/openmw/mwrender/
 * camera.cpp Camera::setPitch (323-331) holds the camera's pitch within pi/2 less 0.000001 either way, and
 * mwworld/worldimp.cpp rotateObject (1194) the player's own x rotation within pi/2 (read, not copied). Quake, and
 * AmiWind before v0.0.76, stopped the view at 70 up and 80 down (cl_input.c CL_AdjustAngles, in_amiga.c IN_Move).
 *
 * AmiWind's limit is 89 degrees either way, one degree short of straight up or down:
 * - the server gets the view's pitch in whole degrees (common.c MSG_WriteAngle: the degrees cut to a whole number, then
 *   256 steps a turn), so any limit from 89 to just under 90 gives the game's own aims (the server's v_angle: the
 *   weapon, the spell, the use) the same 88.6;
 * - Quake's upright sprites (r_sprite.c SPR_VP_PARALLEL_UPRIGHT) are not drawn while the view is within one degree of
 *   straight up or down (cos 1 degree = 0.999848): at 89 they still are (sin 89 = 0.9998477);
 * - every heading read from the view's forward keeps a level part (cos 89 = 0.0175), never nothing to read;
 * - the tangent of the limit (57.29) stays a plain number for the automation's stand band (aw_interact.h).
 * The drawn view never passes it either: view.c V_CalcRefdef clamps the pitch again once the damage kick, the idle sway
 * and the punch (a shield block's, aw_combat.c) are added, so none of them tips the view over the top.
 * Every reader: the keys and the mouse (cl_input.c, in_amiga.c), the drawn view (view.c), the third-person and vanity
 * cameras (aw_view.c AW_ViewCamera), the automation (aw_interact.h AW_IX_VIEW_*, aw_aimat.h, aw_listbox_rules.c
 * AW_TpPitch, aw_debug.c aw_aim and aw_view, aw_scene.c's mushroom spots) and the marks that keep a view (aw_dbgmark.c,
 * aw_cam.c, aw_spellmark_rules.c the Mark spell, tools/camera_marks.py). Natively: tests/aga_look_range_test.c.
 */
#ifndef AW_LOOK_H
#define AW_LOOK_H

#define AW_LOOK_UP 89                   /* degrees up at most (the pitch -89) */
#define AW_LOOK_DOWN 89                 /* degrees down at most (the pitch 89) */
#define AW_LOOK_UP_TAN 57.289962f       /* tan(89 degrees): no tangent call (mathlib.c's FPU-safe trig only) */
#define AW_LOOK_DOWN_TAN 57.289962f     /* tan(89 degrees) */
/* The pitch P within the range (positive looks down); a value inside it is kept as it is. A macro, not a function: the
 * engine's units and the host tests' rules files take it without a link dependency. P is read up to three times. */
#define AW_LOOK_CLAMP(p) ((p) > AW_LOOK_DOWN ? (float)AW_LOOK_DOWN : (p) < -AW_LOOK_UP ? -(float)AW_LOOK_UP : (p))
/* 1 when the pitch P is within the range (the ends included) */
#define AW_LOOK_WITHIN(p) ((p) >= -AW_LOOK_UP && (p) <= AW_LOOK_DOWN)

#endif
