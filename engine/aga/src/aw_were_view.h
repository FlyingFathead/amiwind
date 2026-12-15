/* SPDX-License-Identifier: GPL-2.0-or-later
 * The werewolf's first-person view (WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69, v0.0.74): its field of view, the overlay
 * picture over the view, its eye height, and which picture the HUD's hand-to-hand box shows. Pure C (native tests:
 * tests/test_werewolf_first_person_view.py, tests/aga_were_view_test.c); aw_view.c applies it, screen.c draws with it,
 * aw_icons.c picks the box's picture. docs/THIRD_PERSON.md "The werewolf".
 *
 * The rules from OpenMW 0.51 (read, not copied):
 *   apps/openmw/mwworld/player.cpp 469-482: while the player is a werewolf AND in first person the field of view is the
 *   fallback General_Werewolf_FOV (Morrowind.ini [General] "Werewolf FOV", 100 as the game ships it), unless it is 0,
 *   and the werewolf overlay is shown; otherwise the field of view is reset and the overlay hidden;
 *   apps/openmw/mwrender/renderingmanager.cpp 1205: the first-person model keeps its own field of view;
 *   apps/openmw/mwgui/windowmanagerimp.cpp 483-488 and 2380-2387, mwgui/screenfader.cpp: the overlay is the picture
 *   textures\werewolfoverlay.dds over the whole screen at full strength, unless the [GUI] "werewolf overlay" setting is off;
 *   apps/openmw/mwgui/hud.cpp 447-451: unarmed, the weapon box shows icons\k\tx_werewolf_hand.dds in werewolf form and
 *   icons\k\stealth_handtohand.dds otherwise;
 *   apps/openmw/mwrender/camera.cpp 87-99 and 361-367: the first-person camera is the first-person skeleton's "Camera"
 *   node (the werewolf's: meshes\wolf\skin.1st.nif); the third person's focal point stays at the actor's height.
 *
 * Here: the field of view replaces the "fov" setting's value (horizontal, as Quake's) while the player is a werewolf in
 * his own first-person view; the overlay darkens the view through the light table (gfx/colormap.lmp) by the picture's
 * opacity, the picture's own colour (a dark red, RGB 23 12 12) left out; the eye is the player's own eye height times the
 * werewolf's first-person Camera height over the player's (the builder measures both at "idle: start"). */
#ifndef AW_WERE_VIEW_H
#define AW_WERE_VIEW_H

/* Morrowind.ini [General] "Werewolf FOV" as the game ships it: the field of view of an image built before v0.0.74 */
#define AW_WERE_VIEW_FOV_SHIPPED 100.0f
/* the screen's bounds of the field of view (screen.c SCR_CalcRefdef) */
#define AW_WERE_VIEW_FOV_MIN 10.0f
#define AW_WERE_VIEW_FOV_MAX 170.0f
/* the overlay's light-table map (gfx/werewolf-overlay.awo, tools/werewolf_view.py): at most 64 x 64 cells */
#define AW_WERE_OVERLAY_MAX 64
#define AW_WERE_OVERLAY_HEAD 12
#define AW_WERE_OVERLAY_LEVELS 64
/* the HUD's hand-to-hand box in the form, unarmed: the werewolf's picture (tools/prepare_icons.py's row; aw_icons.c
 * shows the player's own, "skill:26", when the image has none) */
#define AW_WERE_HUD_KEY "hud:werewolf"

typedef struct {
    int w,h;                                   /* cells across and down */
    unsigned char rgb[3];                      /* the picture's colour (recorded; not drawn) */
    unsigned char level[AW_WERE_OVERLAY_MAX*AW_WERE_OVERLAY_MAX];   /* each cell's light-table row, 0 (none) to 63 */
} aw_were_overlay_t;

/* 1 while the view is the werewolf's own first person: in the form, not in third person (any orbit, the death camera),
 * not vanished (dbg vanish) and no debug camera or photo mode holding the view */
int AW_WereViewFirstPerson(int form,int third_person,int vanished,int camera_held);
/* the field of view to draw with: WERE_FOV (bounded as the screen bounds the setting) in the werewolf's first person
 * when it is not 0, else FOV, the setting's own */
float AW_WereViewFov(float fov,int were_first,float were_fov);
/* 1 when the overlay is drawn this frame: the werewolf's first person, the setting on, a map loaded, the light table
 * the one the view's pixels are in (TEXEL_DIFFERS 0) and a new frame of the world drawn (FRAME differs from LAST) */
int AW_WereViewOverlayOn(int were_first,int setting,int loaded,int texel_differs,int frame,int last);
/* the eye height above the feet the form has: OWN times RATIO in the form (RATIO > 0), else OWN */
float AW_WereViewEye(float own,int form,float ratio);
/* The view offset the player gets this frame: when CURRENT (view_ofs[2]) is the OTHER form's standing eye (OWN or
 * OWN x RATIO, above MINS_Z, within a hundredth of a unit), *OUT is this form's and 1 is returned; else 0 (a knockdown's
 * fall, a lowered eye of dbg eyeheight, a frame already right: left as they are). */
int AW_WereViewEyeFix(float current,float own,float mins_z,int form,float ratio,float *out);
/* gfx/werewolf-overlay.awo: "AWO1", u16 w, u16 h (1..64), the colour (3 bytes) and a pad byte, then w x h light-table
 * rows (0..63), row by row from the top. 1 when RAW is such a file. */
int AW_WereOverlayParse(const unsigned char *raw,int size,aw_were_overlay_t *out);
/* The overlay over the view rectangle X, Y, W x H of BUFFER (8-bit, ROWBYTES apart): each pixel through the light
 * table's row of the map cell over it (the map stretched over the rectangle, as the original stretches the picture
 * over the screen). Returns the pixels changed. */
long AW_WereOverlayDraw(unsigned char *buffer,int rowbytes,int x,int y,int w,int h,const aw_were_overlay_t *map,
                        const unsigned char *colormap);

#endif
