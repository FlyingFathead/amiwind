/* SPDX-License-Identifier: GPL-2.0-or-later
 * A character-creation person drawn from parts (NPC-STRIP-ALL-72, method 2 of the body: aw_npc_body.h; docs/
 * MODULAR_NPCS.md "Method 2 in the engine"). Pure C, no engine headers: the engine (aw_npc_parts.c reads the face and
 * maps the frames, aw_talkpack.c lends the face to the body and poses it) and the native test (tests/
 * aga_npc_face_test.c) use the same code.
 *
 * The opening's own people (tools/prepare_intro.py INTRO_ACTORS: the census office, the prison ship, the docks) draw a
 * model of 21 baked frames of their own (tools/actor_frames.py: idle 0..7, talk 8..11, blink 12, walk 13..20), not the
 * parts' table. When a worn item of one is taken, its body is composed from the player's parts like everyone else's and
 * posed on the parts' table at the frame its own frame stands for (AW_FaceTableFrame: the bake's samples, tools/
 * npc_geometry.py idle_times and npc_faces.actor_samples, the face frames at idle[0]); its face keeps what its model
 * shows: the mouth with its voice (aw_speech.c AW_SpeechPose: frame 8 + the voice's level) and the blink (frame 12).
 * Those frames' offsets against the shut frame 8 (taken at idle[0], the same body pose) are read from its own model
 * (AW_FaceSource), lent to the composed body's vertices near them (AW_FaceTransfer: inverse square distance weights,
 * the still vertices around included, as the talk pack lends a head's Talk morph, aw_talkpack.c) and added where the
 * body is posed at that frame (AW_FaceApply: posed again through the vertex's bones with the same origin, step and
 * rounding as aw_skel.c AW_SkelPoseVerts). On the opening's eight people (v0.0.72-dev1): 73 to 185 vertices of the
 * composed body take the face, the largest talk offset 1.2 to 2.9 of the body's position steps and the blink 0.5 to
 * 1.1 (the composed body's steps are coarser than the np_ model's: they hold every pose of the table). */
#ifndef AW_NPC_FACE_H
#define AW_NPC_FACE_H

#define AW_FACE_NP_FRAMES 21            /* the np_ model's frames (tools/actor_frames.py) */
#define AW_FACE_SHUT 8                  /* its shut mouth, at idle[0] */
#define AW_FACE_LEVELS 4                /* its frames 9..12 against 8: the talk levels 1..3 and the blink */
#define AW_FACE_SOURCE 640              /* an np_ model's vertices around its face (the opening's eight: at most 517) */
#define AW_FACE_MAX 256                 /* a body's vertices that take the face (the eight: at most 185) */
#define AW_FACE_RADIUS 0.75f            /* an np_ vertex this near a body's vertex lends it its offsets (model units) */
#define AW_FACE_OFF_UNITS 64.0f         /* a body vertex's offsets: its position steps x this, in shorts */

/* the face level of an np_ frame: 1..3 the talk frames 9..11, 4 the blink 12; 0 any other (8: the shut mouth) */
int AW_FaceLevel(int np_frame);
/* the frame of the parts' table an np_ frame is drawn at: idle i (0..7) at its idle group's i/8, walk i (13..20) at its
 * walk group's i/8, the face frames (8..12) at the idle group's first; -1 when the group is not there (FIRST < 0) or
 * the frame is not an np_ frame */
int AW_FaceTableFrame(int np_frame, int idle_first, int idle_last, int walk_first, int walk_last);

typedef struct {
    int n;                                          /* the vertices kept (0: the model shows no face) */
    unsigned long id;                               /* its owner's, new at each fill (a face lent from it is made again) */
    float scale[3], origin[3];                      /* the np_ model's quantisation */
    unsigned char pos[AW_FACE_SOURCE][3];           /* at the shut frame */
    signed char d[AW_FACE_SOURCE][AW_FACE_LEVELS][3];   /* frames 9..12 less 8, in its steps */
} aw_face_source_t;
/* The face of an np_ model from its frames 8..12 (FRAMES[k]: NV vertices of 4 bytes, x y z normal, as the alias loader
 * keeps them), quantised by SCALE and ORIGIN: every vertex that moves, and every vertex within AW_FACE_RADIUS of their
 * box. Returns its vertices; 0 when none moves, or more than AW_FACE_SOURCE. OUT->id is 0: the owner sets it. */
int AW_FaceSource(const unsigned char *const frames[1 + AW_FACE_LEVELS], int nv, const float scale[3],
                  const float origin[3], aw_face_source_t *out);

typedef struct {
    int n;
    unsigned short index[AW_FACE_MAX];
    short off[AW_FACE_MAX][AW_FACE_LEVELS][3];      /* in the body's position steps x AW_FACE_OFF_UNITS */
} aw_face_t;
/* The face lent to a composed body: POSED (NV vertices of 4 bytes) is the body at the face frames' table frame,
 * quantised by SCALE and ORIGIN (its model's), drawn at ACTOR (the race's weight, weight and height: the copy's own
 * scale against the np_ model's). Returns the body's vertices that move (at most AW_FACE_MAX). */
int AW_FaceTransfer(const aw_face_source_t *src, const unsigned char *posed, int nv, const float scale[3],
                    const float origin[3], const float actor[3], aw_face_t *out);
/* LEVEL's offsets (1..AW_FACE_LEVELS) onto OUT, the body posed by AW_SkelPoseVerts from VERTS (its skeletal block's
 * vertices, AW_SKEL_VERT_BYTES each, at REST_SCALE) with the bones WORLD, ORIGIN and STEP: each face vertex posed again
 * through its bones with its offset added before the rounding. Returns the vertices posed again. */
int AW_FaceApply(const aw_face_t *face, int level, const unsigned char *verts, float rest_scale,
                 const float world[][3][4], const float origin[3], const float step[3], unsigned char *out);
/* ACTOR-POSED-VERTS-16BIT-72: the same two for a body posed on the 16-bit grid (aw_skel16.h AW_SkelPoseVerts16, the
 * method aw_pose16 1): POSED and OUT are NV vertices of 4 unsigned shorts (x y z and the normal index's pair, the layout
 * of aw_trivertx16_t), AW_FACE_WIDE_STEPS of them in one step of the byte grid. The face (aw_face_t, its offsets in the
 * byte grid's steps) is the same on either grid: one made on one is applied on the other. */
#define AW_FACE_WIDE_STEPS 257          /* aw_skel16.h AW_POSE16_STEPS */
int AW_FaceTransfer16(const aw_face_source_t *src, const unsigned short *posed, int nv, const float scale[3],
                      const float origin[3], const float actor[3], aw_face_t *out);
int AW_FaceApply16(const aw_face_t *face, int level, const unsigned char *verts, float rest_scale,
                   const float world[][3][4], const float origin[3], const float step[3], unsigned short *out);

#endif
