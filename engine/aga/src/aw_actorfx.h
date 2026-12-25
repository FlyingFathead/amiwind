/* SPDX-License-Identifier: GPL-2.0-or-later
 * Effect parts of a skeletal actor's model, drawn beside its opaque skin (HEART-OF-LORKHAN-LOOK-62,
 * HEART-EFFECT-SHELLS-OPAQUE-64, HEART-DEATH-LIGHT-BURST-MISSING-72; docs/SCRIPTED_ACTORS.md "The Heart's effects").
 *
 * A skeletal model's skin is opaque, so the bake leaves out the shapes it cannot draw: a see-through shell whose
 * texture scrolls, a card at material alpha 0 that its alpha keys bring in, and every particle system. The builder
 * (tools/actor_effects.py) writes what the original shows of them on each frame of the actor's animation table into
 * progs/<model>.afx and their pictures into one Quake sprite; the model's layout (.anm) names the record with a word
 * '*progs/<model>.afx', which the layout reader (aw_anim.c) hands here. Each frame the engine reads the entity's table
 * frame and draws, for each part, what the record says: a sprite part's sprite frame (it faces the view, drawn on the
 * shared effect path, AW_FxSprite) or nothing; a burst part's particles, as many as its share out grew since the
 * entity's last frame (the magic effects' particle rule, AW_FxEmit). The record (little-endian, integers only):
 *   head   AW_AFX_HEAD bytes: "AWAF", version, parts, table frames, sprite frames, sprite side, 4 reserved, the
 *          sprite's path (AW_AFX_PATH)
 *   parts  AW_AFX_PART bytes each (aw_actorfx_rules.c AW_AfxRead)
 *   rows   per part, one byte per table frame: a sprite frame (AW_AFX_HIDDEN: none), a burst's share out (0..255)
 * The rules are pure functions (aw_actorfx_rules.c, host-tested); aw_actorfx.c is the engine glue. */
#ifndef AW_ACTORFX_H
#define AW_ACTORFX_H

#define AW_AFX_MAGIC "AWAF"
#define AW_AFX_VERSION 1
#define AW_AFX_HEAD 48
#define AW_AFX_PART 64
#define AW_AFX_NAME 16
#define AW_AFX_PATH 32
#define AW_AFX_PARTS 24         /* parts a record may hold (the Heart of Lorkhan has 20) */
#define AW_AFX_FRAMES 65535     /* table frames a record may hold */
#define AW_AFX_SPRITE_FRAMES 255
#define AW_AFX_SIDE 128         /* largest sprite side */
#define AW_AFX_HIDDEN 255
#define AW_AFX_OUT 255          /* a burst's share out at its end */
#define AW_AFX_RAMP 8
#define AW_AFX_UNITS 16         /* the record's units a map unit */
#define AW_AFX_SPRITE_HEAD 36   /* the sprite file's header, and each frame's type and header */
#define AW_AFX_SPRITE_FRAME 20
enum {AW_AFX_KIND_SPRITE=1,AW_AFX_KIND_BURST=2};
#define AW_AFX_FALLS 1          /* a burst's flag: its particles fall */

typedef struct {
    int kind,flags,count;       /* count: a sprite part's frames, a burst's particles */
    float offset[3];            /* from the model's origin, its own frame (x forward, y left, z up), map units */
    float width,push;           /* a sprite part: its width and how far it stands toward the view, map units */
    float speed,speed_rand,life,life_rand,jitter[3];   /* a burst: map units a second, seconds, map units */
    unsigned char ramp[AW_AFX_RAMP][3];                /* a burst's colours, brightest first */
    char name[AW_AFX_NAME];
} aw_afx_part_t;

typedef struct {
    int parts,frames,sprite_frames,side;
    char sprite[AW_AFX_PATH];
    aw_afx_part_t part[AW_AFX_PARTS];
    const unsigned char *rows;  /* parts x frames bytes, inside the record read */
} aw_afx_t;

/* Read the record RAW (SIZE bytes) into OUT; 1 when it is whole and sound, else 0 and the reason in WHY. */
int AW_AfxRead(aw_afx_t *out,const unsigned char *raw,long size,char *why,int why_size);
/* 1 when the sprite file RAW (SIZE bytes) holds FRAMES single frames of SIDE x SIDE pixels and nothing more */
int AW_AfxSpriteCheck(const unsigned char *raw,long size,int frames,int side);
/* The record's path from a layout's TEXT: its word '*PATH' ending in ".afx"; 1 and the path in OUT, else 0. */
int AW_AfxLayoutWord(const char *text,char *out,int size);
/* Part PART's byte at table frame FRAME (a frame past the table: its last; before it: its first) */
int AW_AfxByte(const aw_afx_t *a,int part,int frame);
/* Particles a burst of COUNT starts when its share out goes from PREV to SHARE (0..255): what its count had out at
 * SHARE less what it had at PREV; a share below PREV (the group played again) starts over from 0. */
int AW_AfxBurst(int count,int prev,int share);
/* The bytes the sprite loader asks for N frames of SIDE x SIDE at BPP bytes a pixel (sizes of the model.c blocks,
 * each 8-aligned), or -1 when they overflow. */
long AW_AfxSpriteBytes(int n,int side,int bpp,int sprite_head,int frame_desc,int frame_head);
/* The width a part's card of baked WIDTH is drawn at, LEN from the view, and in STEP how far it stands toward the view.
 * A glow (PUSH 0) is a flat card in the original too: as baked, at its place. A shell is a ball: its card stands PUSH
 * toward the view (unless the view is within 1.25 PUSH of its middle) and is drawn at the width that covers the angle
 * its silhouette covers, a ball of half the width seen from LEN (asin(h/len)), wherever the card stands; the view
 * within 1/16 of that ball's edge or inside it: as baked, at its middle. */
float AW_AfxCardWidth(float width,float push,float len,float *step);

/* ---- engine glue (aw_actorfx.c) ---- */
void AW_ActorFxInit(void);
void AW_ActorFxUpdate(void);   /* cl_main.c, after AW_AtmosUpdate */
#endif
