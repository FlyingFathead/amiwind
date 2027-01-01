/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg rcount 5 (aw_faceuse.c): where each face sent to be drawn ends, per model (PRISON-SHIP-RENDER-COST-56).
 * Off (any other value of aw_rcount) it costs one test a frame in R_BeginEdgeFrame and one for each face that is not
 * put on the surface list; the drawing of the rows is the same code, called the same way.
 */
#ifndef AW_FACEUSE_H
#define AW_FACEUSE_H

#if defined(AMIGA) || defined(AW_FACE_USE)      /* AW_FACE_USE: the host test of the counter */
typedef void (*aw_row_t) (void);
extern int aw_faceuse;                          /* 1: the faces of the next view are counted */
aw_row_t AW_FaceUseBegin (aw_row_t draw);
void AW_FaceUseOff (int on_view);
void AW_FaceUseFrame (int on, double now);
/* R_BeginEdgeFrame: DRAW makes the spans of one row; in a counted view AW_FaceUseBegin puts its own function before it */
#define AW_FACE_ROWS(draw) do { if (aw_faceuse) (draw) = AW_FaceUseBegin (draw); } while (0)
/* R_RenderFace, R_RenderBmodelFace: this face has no edge record; ON_VIEW: an edge of it was left after the clipping */
#define AW_FACE_OFF(on_view) do { if (aw_faceuse) AW_FaceUseOff (on_view); } while (0)
#else   /* host tests of the renderer's files: no counter linked */
#define AW_FACE_ROWS(draw) ((void)0)
#define AW_FACE_OFF(on_view) ((void)0)
#endif

#endif
